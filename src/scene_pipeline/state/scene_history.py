"""Bounded immutable scene snapshots for additive exports, not trigger evaluation."""

from collections import deque

from ..types import SceneState


class SceneHistory:
    """Retain sparsely sampled past states with complete equal-time batches.

    Args: retention_s bounds age; interval_s spaces snapshots; max_snapshots
        bounds memory. observe() receives the state after each extracted message.
    """

    def __init__(self, retention_s: float, interval_s: float, max_snapshots: int):
        """Initialize recording-local history. Returns: None."""
        self.retention_ns = int(retention_s * 1e9)
        self.interval_ns = int(interval_s * 1e9)
        self.records = deque(maxlen=max_snapshots)
        self.pending = None

    def observe(self, state: SceneState) -> None:
        """Replace equal-time pending states; commit only completed older batches."""
        if self.pending is not None and state.timestamp_ns < self.pending.timestamp_ns:
            raise ValueError("Scene history must be chronological")
        if self.pending is not None and state.timestamp_ns > self.pending.timestamp_ns:
            self._commit(self.pending)
        self.pending = state
        self._prune(state.timestamp_ns)

    def _commit(self, state: SceneState) -> None:
        """Keep the next spaced observation without manufacturing missing objects."""
        if "objects.tracked" not in state.channels:
            return
        if (
            not self.records
            or state.timestamp_ns - self.records[-1].timestamp_ns >= self.interval_ns
        ):
            self.records.append(state)

    def _prune(self, timestamp_ns: int) -> None:
        """Release observations older than the permitted recording-time horizon."""
        cutoff = timestamp_ns - self.retention_ns
        while self.records and self.records[0].timestamp_ns < cutoff:
            self.records.popleft()

    def snapshots(self, timestamp_ns: int) -> tuple[SceneState, ...]:
        """Return strictly past snapshots; current scene is exported separately.

        Args: timestamp_ns is the inclusive decision cutoff.
        Returns: Oldest-first states. Selection does not mutate an active replay.
        """
        candidates = list(self.records)
        if self.pending is not None and self.pending.timestamp_ns < timestamp_ns:
            due = (
                not candidates
                or self.pending.timestamp_ns - candidates[-1].timestamp_ns
                >= self.interval_ns
            )
            if due and "objects.tracked" in self.pending.channels:
                candidates.append(self.pending)
        oldest = timestamp_ns - self.retention_ns
        selected = [
            state for state in candidates if oldest <= state.timestamp_ns < timestamp_ns
        ]
        return tuple(selected[-self.records.maxlen :])
