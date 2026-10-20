"""Causal state storage with explicit TF and MarkerArray state semantics."""

from collections import deque
from dataclasses import replace
from types import MappingProxyType

from ..types import ChannelUpdate, SceneState


class StateStore:
    """Current channel storage.

    Args: transform_history_s bounds dynamic TF history for time-aligned lookup.
    """

    def __init__(self, transform_history_s: float = 5.0):
        """Initialize stores. Args: transform_history_s is seconds. Returns: None."""
        self.channels = {}
        self._static = {}
        self._dynamic = {}
        self._markers = {}
        self._tf_history_ns = int(transform_history_s * 1e9)

    def update(self, item: ChannelUpdate) -> None:
        """Apply one update.

        Args: item is received in chronological order.
        Returns: None; empty snapshots replace observations, marker events replay.
        """
        if item.channel.startswith("transforms."):
            self._update_transforms(item)
            return
        if item.channel in ("lanes.markers", "traffic.intersection_markers"):
            self._update_markers(item)
            return
        previous = self.channels.get(item.channel)
        if (
            previous is not None
            and item.source_ns is not None
            and previous.source_ns is not None
        ):
            if item.source_ns < previous.source_ns:
                return
        self.channels[item.channel] = item

    def _update_transforms(self, item: ChannelUpdate) -> None:
        """Merge TF edges.

        Args: item contains transform dictionaries.
        Returns: None; history stays bounded by receipt time.
        """
        if item.persistent:
            for edge in item.data:
                self._static[(edge["parent"], edge["child"])] = edge
            self.channels[item.channel] = replace(
                item, data=tuple(self._static.values())
            )
            return
        for edge in item.data:
            key = (edge["parent"], edge["child"])
            history = self._dynamic.setdefault(key, deque())
            history.append(edge)
        cutoff = item.received_ns - self._tf_history_ns
        for history in self._dynamic.values():
            while history and history[0]["received_ns"] < cutoff:
                history.popleft()
        data = tuple(edge for history in self._dynamic.values() for edge in history)
        self.channels[item.channel] = replace(item, data=data)

    def _update_markers(self, item: ChannelUpdate) -> None:
        """Replay marker actions.

        Args: item contains marker events.
        Returns: None; marker lifetimes start at receipt time.
        """
        markers = self._markers.setdefault(item.channel, {})
        for marker in item.data:
            key = (marker["namespace"], marker["id"])
            if marker["action"] == 3:
                markers.clear()
            elif marker["action"] == 2:
                markers.pop(key, None)
            elif marker["action"] == 0:
                duration = marker["lifetime_ns"]
                expiry = item.received_ns + duration if duration > 0 else None
                markers[key] = (marker, expiry)
        self.channels[item.channel] = item

    def snapshot(self, timestamp_ns: int) -> SceneState:
        """Create an immutable mapping snapshot.

        Args: timestamp_ns is the current causal cutoff.
        Returns: SceneState with live marker geometry and shared array payloads.
        """
        channels = dict(self.channels)
        for name, markers in self._markers.items():
            active = tuple(
                m
                for m, expiry in markers.values()
                if expiry is None or timestamp_ns < expiry
            )
            channels[name] = replace(channels[name], data=active, persistent=True)
        return SceneState(timestamp_ns, MappingProxyType(channels))
