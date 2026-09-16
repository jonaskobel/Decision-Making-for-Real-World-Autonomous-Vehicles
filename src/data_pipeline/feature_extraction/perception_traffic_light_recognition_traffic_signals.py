"""Features from /perception/traffic_light_recognition/traffic_signals.

Message schema: autoware_perception_msgs/msg/TrafficLightGroupArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_traffic_light_groups
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PerceptionTrafficLightRecognitionTrafficSignalsFeatures(TopicFeatures):
    """Sample-aligned features for /perception/traffic_light_recognition/traffic_signals."""


class PerceptionTrafficLightRecognitionTrafficSignals(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/perception/traffic_light_recognition/traffic_signals"
    MESSAGE_TYPE = "autoware_perception_msgs/msg/TrafficLightGroupArray"
    RESULT_TYPE = PerceptionTrafficLightRecognitionTrafficSignalsFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "signal_count",
            "element_count",
            "red_element_count",
            "green_element_count",
            "solid_on_element_count",
            "flashing_element_count",
            "min_element_confidence",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "signals",
            "enum_schema",
        )
    )

    def _extract_row(self, message):
        return extract_traffic_light_groups(message)
