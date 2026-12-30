"""Bounded histories of measured speed; thresholds are chosen by each consumer."""

from collections import deque

import numpy as np

from ..types import ChannelUpdate


class TrackHistory:
    """Motion history.

    Args: retention_s bounds memory; max_gap_s breaks unsupported duration claims.
    """

    def __init__(self, retention_s: float, max_gap_s: float):
        """Initialize histories. Args: time limits in seconds. Returns: None."""
        self.retention_ns = int(retention_s * 1e9)
        self.max_gap_ns = int(max_gap_s * 1e9)
        self.records = {}
        self._last_objects = set()

    def update(self, item: ChannelUpdate) -> None:
        """Record fresh ego/object speed observations.

        Args: item is an extracted update.
        Returns: None. Duplicate/out-of-order source stamps do not extend duration.
        """
        if item.channel not in ("objects.tracked", "ego.motion"):
            return
        timestamp = item.source_ns
        if timestamp is None or timestamp > item.received_ns:
            return
        if item.received_ns - timestamp > self.max_gap_ns:
            return
        if item.channel == "ego.motion":
            self._append(
                "__ego__", timestamp, float(np.linalg.norm(item.data.velocity[:2]))
            )
        else:
            present = set(map(str, item.data.ids))
            for missing in self._last_objects - present:
                self.records.pop(missing, None)
            for identity, velocity in zip(item.data.ids, item.data.velocity):
                self._append(
                    str(identity), timestamp, float(np.linalg.norm(velocity[:2]))
                )
            self._last_objects = present
        self.prune(item.received_ns)

    def _append(self, identity: str, timestamp_ns: int, speed: float) -> None:
        """Append one measurement.

        Args: identity is a track key; timestamp_ns is source time; speed is m/s.
        Returns: None.
        """
        history = self.records.setdefault(identity, deque())
        if history and timestamp_ns <= history[-1][0]:
            return
        history.append((timestamp_ns, speed))

    def prune(self, timestamp_ns: int) -> None:
        """Discard old measurements.

        Args: timestamp_ns is current receipt time.
        Returns: None.
        """
        cutoff = timestamp_ns - self.retention_ns
        for identity in tuple(self.records):
            history = self.records[identity]
            while history and history[0][0] < cutoff:
                history.popleft()
            if not history:
                del self.records[identity]

    def motion_duration(
        self, identity: str, timestamp_ns: int, max_speed_mps: float
    ) -> float | None:
        """Measure the observed suffix below a speed threshold.

        Args: identity selects a track; timestamp_ns is cutoff; max_speed_mps is
            the stationary threshold.
        Returns: Observed duration in seconds, 0 for moving, None for stale/unknown.
            The result is a lower bound, never an inferred pre-recording duration.
        """
        history = self.records.get(identity)
        if not history:
            return None
        latest, speed = history[-1]
        if latest > timestamp_ns or timestamp_ns - latest > self.max_gap_ns:
            return None
        if not np.isfinite(speed):
            return None
        if speed > max_speed_mps:
            return 0.0
        earliest = latest
        for time, value in reversed(history):
            if (
                earliest - time > self.max_gap_ns
                or not np.isfinite(value)
                or value > max_speed_mps
            ):
                break
            earliest = time
        return (latest - earliest) / 1e9
