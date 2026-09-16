"""Features from /edgar/can/lane_change_assist_left_state.

Message schema: std_msgs/msg/Bool, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanLaneChangeAssistLeftStateFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/lane_change_assist_left_state."""


class EdgarCanLaneChangeAssistLeftState(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/lane_change_assist_left_state"
    MESSAGE_TYPE = "std_msgs/msg/Bool"
    RESULT_TYPE = EdgarCanLaneChangeAssistLeftStateFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("data",))
