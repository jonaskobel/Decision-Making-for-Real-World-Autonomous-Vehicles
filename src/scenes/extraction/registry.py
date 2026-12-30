"""Explicit extractor wiring; no scanning, reflection or import-time registry."""

from ..interfaces import Extractor
from ..types import BagMessage, ChannelUpdate
from .ego import EgoExtractor
from .objects import ObjectExtractor
from .lanes import LaneExtractor
from .traffic import TrafficExtractor
from .transforms import TransformExtractor


class ExtractorRegistry:
    """Topic/channel routing.

    Args: extractors is an optional sequence of explicit producer instances.
    """

    def __init__(self, extractors=()):
        """Register initial producers. Args: extractors is iterable. Returns: None."""
        self._by_topic = {}
        self._providers = {}
        for extractor in extractors:
            self.register(extractor)

    def register(self, extractor: Extractor) -> None:
        """Add a producer.

        Args: extractor implements topics/provides/extract.
        Returns: None. Raises: ValueError for duplicate channels.
        """

        duplicate = set(extractor.provides) & self._providers.keys()
        if duplicate:
            raise ValueError(f"Duplicate channel providers: {sorted(duplicate)}")

        for channel in extractor.provides:
            self._providers[channel] = extractor

        for topic in extractor.topics:
            self._by_topic.setdefault(topic, []).append(extractor)

    @property
    def topics(self) -> tuple[str, ...]:
        """Return all explicitly registered ROS topic names."""
        return tuple(self._by_topic)

    def validate(self, required: tuple[str, ...]) -> None:
        """Check rule dependencies.

        Args: required lists channel names.
        Returns: None. Raises: ValueError for missing producers.
        """

        missing = set(required) - self._providers.keys()
        if missing:
            raise ValueError(f"No extractor provides: {sorted(missing)}")

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Route a decoded message.

        Args: message is the shared envelope.
        Returns: Updates from its registered consumers.
        """

        results = []
        for extractor in self._by_topic.get(message.topic, ()):
            updates = extractor.extract(message)

            if any(item.channel not in extractor.provides for item in updates):
                raise ValueError("Extractor emitted an undeclared channel")

            results.extend(updates)
        return tuple(results)


def default_registry() -> ExtractorRegistry:
    """Build standard wiring. Returns: Registry with ego/object/lane/traffic/TF producers."""

    return ExtractorRegistry(
        (
            EgoExtractor(),
            ObjectExtractor(),
            LaneExtractor(),
            TrafficExtractor(),
            TransformExtractor(),
        )
    )
