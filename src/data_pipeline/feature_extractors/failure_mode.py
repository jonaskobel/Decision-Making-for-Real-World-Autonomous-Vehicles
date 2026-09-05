from __future__ import annotations

from enum import IntEnum
from math import isfinite
from typing import Any
from utils.helpers import RosMessageUtils


class ControlMode(IntEnum):
    NO_COMMAND = 0
    AUTONOMOUS = 1
    AUTONOMOUS_STEER_ONLY = 2
    AUTONOMOUS_VELOCITY_ONLY = 3
    MANUAL = 4
    DISENGAGED = 5
    NOT_READY = 6


class FailureModeDetection:
    """Extract control modes and aggregate continuous mode intervals.

    Use a fresh instance for each message stream. ``process`` returns every
    sample unchanged by filtering, for ``Processing.feature_extraction``.
    ``finalize`` returns intervals lasting at least ``threshold_s`` seconds,
    for ``Processing.feature_aggregation``. None (or zero) keeps all intervals.

    A mode holds until the next mode change. The last interval ends at the
    last observed timestamp; no duration beyond the observations is assumed.
    Separate occurrences of the same mode are never added together or merged
    across a discarded interval. Timestamps are integer Unix nanoseconds.
    """

    def __init__(self, threshold_s: float | None = None) -> None:
        self._threshold_s = threshold_s
        self._intervals: list[dict[str, int | str | float]] = []
        self._mode: ControlMode | None = None
        self._start_ns: int | None = None
        self._last_ns: int | None = None
        self._ros_massage_utils = RosMessageUtils()

    def process(self, message: Any) -> dict[str, int | str]:
        """Return timestamp_ns, mode and mode_name for one ROS message.

        Accepts ControlModeReport.stamp and messages with header.stamp.
        Unknown modes and decreasing timestamps raise ValueError. Equal
        timestamps are allowed and can produce zero-duration intervals.
        """
        mode = ControlMode(message.mode)
        timestamp_ns = self._ros_massage_utils.timestamp_ns(message)

        if self._last_ns is not None and timestamp_ns < self._last_ns:
            raise ValueError("Control mode timestamps must be non-decreasing.")

        # mode (actual mode from the current message)
        # _mode (running state)
        if mode != self._mode:
            if self._mode is not None:
                self._intervals.append(self._interval(timestamp_ns))
            self._mode = mode
            self._start_ns = timestamp_ns
        self._last_ns = timestamp_ns
        return {
            "timestamp_ns": timestamp_ns,
            "mode": int(mode),
            "mode_name": mode.name,
        }

    def _interval(self, end_ns: int) -> dict[str, int | str | float]:
        assert self._mode is not None and self._start_ns is not None
        return {
            "start_time_ns": self._start_ns,
            "end_time_ns": end_ns,
            "duration_s": (end_ns - self._start_ns) / 1_000_000_000,
            "mode": int(self._mode),
            "mode_name": self._mode.name,
        }

    def finalize(self) -> list[dict[str, int | str | float]]:
        """Return qualifying intervals chronologically; empty input gives [].

        This method does not change state, so repeated calls are safe.
        """
        intervals = list(self._intervals)
        if self._last_ns is not None:
            intervals.append(self._interval(self._last_ns))
        return [
            dict(interval)
            for interval in intervals
            if self._threshold_s is None
            or interval["duration_s"] >= self._threshold_s
        ]
