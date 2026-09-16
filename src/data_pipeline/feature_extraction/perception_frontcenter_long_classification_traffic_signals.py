"""Features from /perception/traffic_light_recognition/frontcenter_long/classification/traffic_signals.

Message schema: tier4_perception_msgs/msg/TrafficLightArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_traffic_light_array
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PerceptionFrontcenterLongClassificationTrafficSignalsFeatures(TopicFeatures):
    """Sample-aligned features for /perception/traffic_light_recognition/frontcenter_long/classification/traffic_signals."""


class PerceptionFrontcenterLongClassificationTrafficSignals(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/perception/traffic_light_recognition/frontcenter_long/classification/traffic_signals"
    MESSAGE_TYPE = "tier4_perception_msgs/msg/TrafficLightArray"
    RESULT_TYPE = PerceptionFrontcenterLongClassificationTrafficSignalsFeatures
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
        return extract_traffic_light_array(message)
