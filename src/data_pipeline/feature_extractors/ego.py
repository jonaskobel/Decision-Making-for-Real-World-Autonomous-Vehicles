from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
import numpy as np
from numpy.typing import NDArray
from data_pipeline.numeric_stats import NumericSeries
from data_pipeline.feature_extractors.extractor import FeatureExtractor

@dataclass(frozen=True, slots=True, eq=False)
class EgoFeatures:
    """Extracted measurement series with shared timestamps."""

    sample_count: int
    start_time_ns: int | None
    end_time_ns: int | None
    timestamps_ns: NDArray[np.int64] = field(repr=False)

    longitudinal_velocity: NumericSeries | None = None
    lateral_velocity: NumericSeries | None = None
    heading_rate: NumericSeries | None = None
    position_x: NumericSeries | None = None
    position_y: NumericSeries | None = None


FEATURES = {
    "longitudinal_velocity": "twist.twist.linear.x",
    "lateral_velocity": "twist.twist.linear.y",
    "heading_rate": "twist.twist.angular.z",
    "position_x": "pose.pose.position.x",
    "position_y": "pose.pose.position.y",
}


class Ego(FeatureExtractor):
    """Collect selected numeric series from /localization/kinematic_state.

    Use a new instance for each time window.
    finalize() closes extraction and releases the lists.
    """

    _SUPPORTED_FIELDS = frozenset(FEATURES)

    def __init__(self, attribs: Mapping[str, str] | None = None) -> None:
        attribs = dict(FEATURES if attribs is None else attribs)
        unknown = set(attribs) - self._SUPPORTED_FIELDS
        if unknown:
            raise ValueError(f"Unknown features: {sorted(unknown)}")

        super().__init__(attribs)
        self._timestamps_ns: list[int] = []
        self._result: EgoFeatures | None = None


    def process(self, message: Any) -> None:
        if self._result is not None:
            raise RuntimeError(
                "The extractor is closed. "
                "Use a new Ego instance."
            )

        super().process(message)
        self._timestamps_ns.append(self.extract_timstamp_ns(message))

    def finalize(self) -> EgoFeatures:
        if self._result is not None:
            return self._result

        values = self._values
        if values is None:
            raise RuntimeError("The value buffers have already been released.")

        sample_count = len(self._timestamps_ns)
        timestamps = np.asarray(self._timestamps_ns, dtype=np.int64)
        timestamps.setflags(write=False)

        series = {
            name: NumericSeries(np.asarray(samples, dtype=np.float64))
            for name, samples in values.items()
        }
        result = EgoFeatures(
            sample_count=sample_count,
            start_time_ns=self._timestamps_ns[0] if sample_count else None,
            end_time_ns=self._timestamps_ns[-1] if sample_count else None,
            timestamps_ns=timestamps,
            **series,
        )

        self._result = result
        self._release_values()
        self._timestamps_ns.clear()
        return result