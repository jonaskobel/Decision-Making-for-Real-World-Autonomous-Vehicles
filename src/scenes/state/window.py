"""Shared update references for active observation episodes."""

from ..types import ChannelUpdate, EpisodeEvent, SceneState, SceneWindow


class WindowBuffer:
    """Observation cache. Args: None; only active windows retain dynamic history."""

    def __init__(self):
        """Initialize empty windows. Returns: None."""
        self._windows = {}

    def start(self, event: EpisodeEvent, state: SceneState) -> None:
        """Open an episode with its already-known context.

        Args: event is STARTED; state supplies initial channel values.
        Returns: None.
        """
        self._windows[event.key] = list(state.channels.values())

    def append(self, item: ChannelUpdate) -> None:
        """Share a new update with active windows.

        Args: item is an extracted immutable update.
        Returns: None; payload arrays are not copied.
        """
        for updates in self._windows.values():
            updates.append(item)

    def discard(self, key: str) -> None:
        """Release one window. Args: key is the episode key. Returns: None."""
        self._windows.pop(key, None)

    def finish(self, event: EpisodeEvent, state: SceneState) -> SceneWindow:
        """Close a confirmed window.

        Args: event is CONFIRMED; state is the causal confirmation snapshot.
        Returns: Independent SceneWindow retaining shared immutable payloads.
        """
        updates = self._windows.pop(event.key)
        return SceneWindow(
            event.start_ns, event.timestamp_ns, tuple(updates), state, event
        )
