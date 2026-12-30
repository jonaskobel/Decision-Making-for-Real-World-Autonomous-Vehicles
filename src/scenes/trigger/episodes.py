"""Continuous confirmation and once-per-episode sampling."""

from dataclasses import dataclass, replace

from ..types import TriggerResult, EpisodeEvent


@dataclass
class Episode:
    """Internal lifecycle.

    Args: key/group/anchor identify the event; start_ns is first TRUE; result is
        latest evidence; confirmed latches until a reliable FALSE interval.
    """

    key: str
    group: str
    anchor: str
    start_ns: int
    result: TriggerResult
    confirmed: bool = False
    clear_since_ns: int | None = None


class EpisodeManager:
    """Persistent event confirmation.

    Args: duration_s is required TRUE time; rearm_s is reliable FALSE time.
        UNKNOWN cancels an unconfirmed window and never rearms a confirmed one.
    """

    def __init__(self, duration_s: float, rearm_s: float):
        """Initialize state. Args: durations are seconds. Returns: None."""
        self.duration_ns = int(duration_s * 1e9)
        self.rearm_ns = int(rearm_s * 1e9)
        self.episodes = {}

    @property
    def next_deadline_ns(self) -> int | None:
        """Return earliest unconfirmed deadline, or None."""
        deadlines = [
            e.start_ns + self.duration_ns
            for e in self.episodes.values()
            if not e.confirmed
        ]
        return min(deadlines, default=None)

    def update(
        self, timestamp_ns: int, results: tuple[TriggerResult, ...]
    ) -> tuple[EpisodeEvent, ...]:
        """Advance all groups.

        Args: timestamp_ns is replay time; results includes every configured group.
        Returns: Transition events; the same confirmed episode emits once.
        """
        events = []
        for result in results:
            events.extend(self._advance_group(timestamp_ns, result))
        return tuple(events)

    def _advance_group(self, time: int, result: TriggerResult) -> list[EpisodeEvent]:
        """Advance one group's anchored episodes.

        Args: time is receipt cutoff; result is a group result.
        Returns: Transitions for this group.
        """
        events = []
        active = (
            set(result.anchors or ("__scene__",)) if result.status == "true" else set()
        )
        existing = [e for e in self.episodes.values() if e.group == result.name]
        for episode in existing:
            matches = episode.anchor in active
            events.extend(self._advance_episode(time, episode, result, matches))
        for anchor in sorted(active):
            key = f"{result.name}:{anchor}"
            if key in self.episodes:
                continue
            bound = replace(result, anchors=() if anchor == "__scene__" else (anchor,))
            episode = Episode(key, result.name, anchor, time, bound)
            self.episodes[key] = episode
            events.append(EpisodeEvent("started", key, time, time, bound))
        return events

    def _advance_episode(
        self, time: int, episode: Episode, result: TriggerResult, matches: bool
    ) -> list[EpisodeEvent]:
        """Apply one lifecycle transition.

        Args: time/result are current; episode is mutable state; matches binds identity.
        Returns: Zero or one transition.
        """
        if matches:
            episode.clear_since_ns = None
            episode.result = replace(result, anchors=episode.result.anchors)
            if not episode.confirmed and time >= episode.start_ns + self.duration_ns:
                episode.confirmed = True
                return [
                    EpisodeEvent(
                        "confirmed", episode.key, episode.start_ns, time, episode.result
                    )
                ]
            return []
        if not episode.confirmed:
            del self.episodes[episode.key]
            kind = "incomplete" if result.status == "unknown" else "cancelled"
            current = replace(result, anchors=episode.result.anchors)
            return [EpisodeEvent(kind, episode.key, episode.start_ns, time, current)]
        if result.status == "unknown":
            episode.clear_since_ns = None
            return []
        if episode.clear_since_ns is None:
            episode.clear_since_ns = time
        if time - episode.clear_since_ns >= self.rearm_ns:
            del self.episodes[episode.key]
            current = replace(result, anchors=episode.result.anchors)
            return [
                EpisodeEvent("rearmed", episode.key, episode.start_ns, time, current)
            ]
        return []

    def finish(self, timestamp_ns: int) -> tuple[EpisodeEvent, ...]:
        """Close the recording.

        Args: timestamp_ns is the last observed cutoff, never a fabricated future.
        Returns: INCOMPLETE events for unfinished observations.
        """
        events = tuple(
            EpisodeEvent("incomplete", e.key, e.start_ns, timestamp_ns, e.result)
            for e in self.episodes.values()
            if not e.confirmed
        )
        self.episodes.clear()
        return events
