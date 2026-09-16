from collections.abc import Mapping
from dataclasses import dataclass, field
from operator import attrgetter
from typing import Any

class FeatureExtractor:
    """Collect arbitrary field values using dotted attribute paths.

    Values retain their original types without conversion or deep copying.
    Mutable values, including sequences and nested messages, are stored by
    reference. Treat processed messages and their values as immutable.
    """

    def __init__(self, features: Mapping[str, str]) -> None:
        features = dict(features)
        self._values: dict[str, list[Any]] | None = {
            name: [] for name in features
        }
        self._getter = attrgetter(*features.values()) if features else None
        self._single_feature = len(features) == 1
        self._targets = tuple(
            (index, values.append)
            for index, values in enumerate(self._values.values())
        )

    def process(self, message: Any) -> None:
        getter = self._getter
        if getter is None:
            if self._values is None:
                raise RuntimeError("Value extraction is closed.")
            return  # No fields selected.

        # Read all fields before modifying any lists.
        row = getter(message)
        if self._single_feature:
            row = (row,)

        for index, append in self._targets:
            append(row[index])

    @staticmethod
    def extract_timstamp_ns(message: Any) -> int: 
        stamp = message.header.stamp
        return stamp.sec * 1_000_000_000 + stamp.nanosec


    def get_values(self) -> list[Any]:
        """Return a shallow copy of the collected values before buffer release."""
        if self._values is None:
            raise RuntimeError("The value buffers have already been released.")
        return self._values.copy()

    def _release_values(self) -> None:
        """Release the value buffers and close value extraction."""
        self._values = None
        self._targets = ()
        self._getter = None