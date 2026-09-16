"""Shared, window-scoped extraction with atomic rows and explicit time sources."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from numbers import Integral, Real
from operator import attrgetter
from types import MappingProxyType
from typing import Any, ClassVar

import numpy as np
from numpy.typing import NDArray

from data_pipeline.numeric_stats import NumericSeries


def freeze_value(value: Any) -> Any:
    """Snapshot projected records without retaining mutable ROS messages."""

    if isinstance(value, Mapping):
        return MappingProxyType({key: freeze_value(item) for key, item in value.items()})
    
    if isinstance(value, np.ndarray):
        return freeze_value(value.tolist())
    
    if isinstance(value, (list, tuple)):
        return tuple(freeze_value(item) for item in value)
    
    if isinstance(value, (str, bytes, bool, int, float, type(None), np.generic)):
        return value.item() if isinstance(value, np.generic) else value
    raise TypeError(f"Project {type(value).__name__} into scalars or records before extraction.")


def plain_value(value: Any) -> Any:
    """Project small structured fields; callers must exclude binary sensor payloads."""

    if isinstance(value, (str, bytes, bool, int, float, type(None), np.generic)):
        return value.item() if isinstance(value, np.generic) else value
    
    if isinstance(value, Mapping):
        return {key: plain_value(item) for key, item in value.items()}
    
    if isinstance(value, np.ndarray):
        return value.tolist()
    
    if hasattr(value, "get_fields_and_field_types"):
        names = value.get_fields_and_field_types()
        return {name: plain_value(getattr(value, name)) for name in names}
    
    if hasattr(value, "__slots__"):
        names = value.__slots__
        if isinstance(names, str):
            names = (names,)
        return {name.lstrip("_"): plain_value(getattr(value, name)) for name in names
                if name not in {"__dict__", "__weakref__"}}
    
    if hasattr(value, "__dict__"):
        return {name: plain_value(item) for name, item in vars(value).items()
                if not name.startswith("_")}
    try:
        return tuple(plain_value(item) for item in value)
    except TypeError as exc:
        raise TypeError(f"Unsupported projected field: {type(value).__name__}") from exc


def _stamp_ns(stamp: Any) -> int:
    seconds, nanoseconds = stamp.sec, stamp.nanosec
    if any(isinstance(value, bool) or not isinstance(value, Integral)
           for value in (seconds, nanoseconds)):
        raise TypeError("ROS timestamp components must be integers.")
    
    if not 0 <= nanoseconds < 1_000_000_000:
        raise ValueError("ROS nanosec must be in [0, 1000000000).")
    
    return int(seconds) * 1_000_000_000 + int(nanoseconds)


def resolve_timestamp(
        message: Any, 
        timestamp_ns: int | None = None
        ) -> tuple[int, str]:
    
    """Prefer source stamps; recording time is only a fallback for unstamped types.

    A zero stamp is retained. Invalid stamps raise instead of silently using log time.
    MarkerArray and TFMessage have per-element stamps, not a single batch stamp.
    """
    header = getattr(message, "header", None)
    if header is not None and hasattr(header, "stamp"):
        return _stamp_ns(header.stamp), "header.stamp"
    
    if hasattr(message, "stamp"):
        return _stamp_ns(message.stamp), "stamp"
    
    if timestamp_ns is None:
        raise AttributeError(
            f"{type(message).__name__} has no header.stamp or stamp; "
            "pass timestamp_ns=record.log_time."
        )
    
    if isinstance(timestamp_ns, bool) or not isinstance(timestamp_ns, Integral):
        raise TypeError("timestamp_ns must be an integer number of nanoseconds.")
    
    return int(timestamp_ns), "log_time"


class FeatureExtractor:
    """Collect dotted attribute paths, preserving the original field types.

    Values are retained by reference in this low-level collector. Topic extractors
    below snapshot their projected records. A new instance is needed per window.
    """

    def __init__(self, features: Mapping[str, str]) -> None:
        self._features = dict(features)
        self._values: dict[str, list[Any]] | None = {name: [] for name in features}
        self._getter = attrgetter(*features.values()) if features else None
        self._single_feature = len(features) == 1

    def process(self, message: Any) -> None:
        if self._values is None:
            raise RuntimeError("Value extraction is closed.")
        if self._getter is None:
            return
        row = self._getter(message)
        if self._single_feature:
            row = (row,)
        for values, value in zip(self._values.values(), row):
            values.append(value)

    @staticmethod
    def extract_timestamp_ns(message: Any) -> int:
        return resolve_timestamp(message)[0]

    # Compatibility with the original misspelled public method.
    extract_timstamp_ns = extract_timestamp_ns

    def get_values(self) -> dict[str, list[Any]]:
        """Copy the dictionary and lists; contained low-level values stay shared."""

        if self._values is None:
            raise RuntimeError("The value buffers have already been released.")
        
        return {name: list(values) 
                for name, values in self._values.items()}

    def _release_values(self) -> None:
        self._values = None
        self._getter = None


@dataclass(frozen=True, slots=True, eq=False)
class TopicFeatures:
    """Immutable sample-aligned measurements in message arrival order.

    Numeric fields provide NumericSeries statistics. Categorical values and
    variable-length per-message records remain tuples. No synchronization or
    cross-topic risk assessment is implied by a single-topic extraction.
    """

    sample_count: int
    start_time_ns: int | None
    end_time_ns: int | None
    timestamps_ns: NDArray[np.int64] = field(repr=False)
    frame_ids: tuple[str | None, ...]
    timestamp_sources: tuple[str, ...]
    numeric: Mapping[str, NumericSeries] = field(repr=False)
    records: Mapping[str, tuple[Any, ...]] = field(repr=False)

    def __getattr__(self, name: str) -> Any:

        if name.startswith("_"):
            raise AttributeError(name)
        
        for attribute in ("numeric", "records"):
            try:
                values = object.__getattribute__(self, attribute)
            except AttributeError:
                continue

            if name in values:
                return values[name]
        
        raise AttributeError(f"{type(self).__name__} has no feature {name!r}.")


class TopicFeatureExtractor(FeatureExtractor):
    """Shared process/finalize lifecycle for the individual ROS topic classes."""

    TOPIC: ClassVar[str] = ""
    MESSAGE_TYPE: ClassVar[str] = ""
    FEATURES: ClassVar[Mapping[str, str]] = {}
    NUMERIC_FIELDS: ClassVar[frozenset[str]] = frozenset()
    RECORD_FIELDS: ClassVar[frozenset[str]] = frozenset()
    RESULT_TYPE: ClassVar[type[TopicFeatures]] = TopicFeatures

    def __init__(self, 
                 features: Mapping[str, str] | None = None
                 ) -> None:
        
        if features is not None:
            if type(self)._extract_row is not TopicFeatureExtractor._extract_row:
                raise ValueError("Projected topic extractors do not accept a field-path selection.")
            
            unknown = set(features) - self.FEATURES.keys()
            if self.FEATURES and unknown:
                raise ValueError(f"Unknown features: {sorted(unknown)}")
            
            self.NUMERIC_FIELDS = self.NUMERIC_FIELDS & features.keys()
            self.RECORD_FIELDS = self.RECORD_FIELDS & features.keys()

        super().__init__(self.FEATURES if features is None else features)
        self._timestamps_ns: list[int] = []
        self._frame_ids: list[str | None] = []
        self._timestamp_sources: list[str] = []
        self._result: TopicFeatures | None = None

    def _extract_row(
            self, message: Any
            ) -> dict[str, Any]:
        
        if self._getter is None:
            return {}
        
        row = self._getter(message)
        if self._single_feature:
            row = (row,)

        return {name: plain_value(value) 
                for name, value in zip(self._features, row)}

    def process(
            self, 
            message: Any, 
            *, 
            timestamp_ns: int | None = None
            ) -> None:
        
        if self._values is None:
            raise RuntimeError("The extractor is closed. Use a new instance per window.")
        
        timestamp, source = resolve_timestamp(message, timestamp_ns)

        if not -(2**63) <= timestamp < 2**63:
            raise ValueError("Timestamp is outside the int64 nanosecond range.")
        
        # Validate and snapshot the complete row before mutating any buffers.
        row = {name: freeze_value(value) 
               for name, value in self._extract_row(message).items()}
        
        if self._timestamps_ns and row.keys() != self._values.keys():
            raise ValueError("Extracted feature names changed within a time window.")
        
        for name in self.NUMERIC_FIELDS & row.keys():

            value = row[name]
            
            if value is not None and not isinstance(value, Real):
                raise TypeError(f"Numeric feature {name!r} is not a scalar number.")
            
        frame_id = getattr(getattr(message, "header", None), "frame_id", None)

        if not self._timestamps_ns:
            self._values = {name: [] 
                            for name in row}
            
        for name, value in row.items():
            self._values[name].append(value)

        self._timestamps_ns.append(timestamp)
        self._frame_ids.append(frame_id)
        self._timestamp_sources.append(source)

    def process_record(
            self, 
            message: Any, 
            timestamp_ns: int
            ) -> None:
        """Reader adapter, including MCAP time for messages without a top-level stamp."""

        self.process(message, timestamp_ns=timestamp_ns)

    def finalize(self) -> TopicFeatures:
        if self._result is not None:
            return self._result
        
        if self._values is None:
            raise RuntimeError("The value buffers have already been released.")
        
        numeric: dict[str, NumericSeries] = {}
        records: dict[str, tuple[Any, ...]] = {}

        # Include declared columns for empty windows as well.
        values = {name: [] 
                  for name in sorted(self.NUMERIC_FIELDS | self.RECORD_FIELDS)}
        
        values.update(self._values)

        for name, samples in values.items():
            is_numeric = name in self.NUMERIC_FIELDS or (
                name not in self.RECORD_FIELDS and not name.endswith("_ns") and bool(samples)
                and any(value is not None for value in samples)
                and all(value is None or (isinstance(value, Real) and not isinstance(value, bool))
                        for value in samples)
                and not any(isinstance(value, Integral) and abs(value) > 2**53 for value in samples)
            )
            if is_numeric:
                numeric[name] = NumericSeries(np.asarray(samples, dtype=np.float64))
            else:
                records[name] = tuple(samples)

        timestamps = np.asarray(self._timestamps_ns, dtype=np.int64)
        timestamps.setflags(write=False)
        result = self.RESULT_TYPE(
            sample_count=len(timestamps),
            start_time_ns=int(timestamps[0]) if len(timestamps) else None,
            end_time_ns=int(timestamps[-1]) if len(timestamps) else None,
            timestamps_ns=timestamps,
            frame_ids=tuple(self._frame_ids),
            timestamp_sources=tuple(self._timestamp_sources),
            numeric=MappingProxyType(numeric),
            records=MappingProxyType(records),
        )

        self._result = result
        self._release_values()
        self._timestamps_ns.clear()
        self._frame_ids.clear()
        self._timestamp_sources.clear()
        return result
