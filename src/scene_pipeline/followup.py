"""Recording-time follow-up scheduling, independent of any model implementation."""

from collections import deque
from dataclasses import dataclass
import math

from .types import SceneWindow


@dataclass(frozen=True)
class FollowupConfig:
    """Optional follow-ups; actions partition the configured decision vocabulary."""

    enabled: bool = False
    sample_interval_s: float = 5.0
    continue_actions: tuple[str, ...] = ('WAIT', 'SLOW_DOWN', 'STOP', 'ABSTAIN')
    stop_actions: tuple[str, ...] = (
        'CONTINUE_ROUTE', 'CONSIDER_LANE_CHANGE_LEFT', 'CONSIDER_LANE_CHANGE_RIGHT',
        'CONSIDER_PASSING_LEFT', 'CONSIDER_PASSING_RIGHT',
    )

    def __post_init__(self):
        """Reject ambiguous actions and invalid sub-nanosecond or nonfinite intervals."""
        if type(self.enabled) is not bool:
            raise ValueError('followup.enabled must be boolean')
        if (isinstance(self.sample_interval_s, bool) or not math.isfinite(self.sample_interval_s)
                or self.sample_interval_s <= 0 or int(self.sample_interval_s * 1e9) < 1):
            raise ValueError('followup.sample_interval_s must be positive and at least 1 ns')
        for name in ('continue_actions', 'stop_actions'):
            entries = getattr(self, name)
            if not isinstance(entries, (list, tuple)) or not entries or any(not isinstance(x, str) or not x for x in entries):
                raise ValueError(f'followup.{name} must be a nonempty action list')
            if len(set(entries)) != len(entries):
                raise ValueError('Duplicate follow-up actions')
            object.__setattr__(self, name, tuple(entries))
        if set(self.continue_actions) & set(self.stop_actions):
            raise ValueError('Follow-up action sets must be disjoint')


class RollingObservation:
    """Bounded update history with the last known value before the window start."""

    def __init__(self, duration_s):
        """Retain this many seconds of updates plus one seed per channel."""
        self.duration_ns = int(duration_s * 1e9)
        self.updates = deque()
        self.seeds = {}

    def prune(self, time_ns):
        """Keep only the window and the latest preceding channel values."""
        while self.updates and self.updates[0].received_ns < time_ns - self.duration_ns:
            item = self.updates.popleft()
            self.seeds[item.channel] = item

    def append(self, item):
        """Append a causal channel update and release expired history."""
        self.updates.append(item)
        self.prune(item.received_ns)

    def window(self, event, state):
        """Return the most recent observation window, without future updates."""
        self.prune(state.timestamp_ns)
        return SceneWindow(state.timestamp_ns - self.duration_ns, state.timestamp_ns,
                           tuple(self.seeds.values()) + tuple(self.updates), state, event)


class FollowupSequence:
    """One active scene sequence with timestamps anchored to the initial sample."""

    def __init__(self, sample, event, config):
        """Start an initial sequence; retain provenance rather than sample payloads."""
        self.initial_id = sample.sample_id
        self.previous_id = None
        self.event = event
        self.config = config
        self.initial_ns = event.timestamp_ns
        self.index = 0
        self.next_ns = None
        self.pending_branches = None

    def metadata(self):
        """Identify the initial/follow-up sample and its scheduled recording time."""
        return dict(sequence_id=self.initial_id, initial_sample_id=self.initial_id,
                    initial_sample_time_ns=str(self.initial_ns),
                    previous_sample_id=self.previous_id, sample_index=self.index,
                    sample_reason='trigger' if self.index == 0 else 'followup',
                    scheduled_time_ns=str(self.initial_ns + self.index * int(self.config.sample_interval_s * 1e9)))

    def advance(self, previous_id=None):
        """Schedule on the original grid, even after a skipped image or slow inference."""
        if previous_id is not None:
            self.previous_id = previous_id
        self.index += 1
        self.next_ns = self.initial_ns + self.index * int(self.config.sample_interval_s * 1e9)
