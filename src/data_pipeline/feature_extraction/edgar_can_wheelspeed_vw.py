"""Features from /edgar/can/wheelspeed_vw.

Message schema: tum_edgar_can_msgs/msg/TUMEdgarWheelspeed, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanWheelspeedVwFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/wheelspeed_vw."""


class EdgarCanWheelspeedVw(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/wheelspeed_vw"
    MESSAGE_TYPE = "tum_edgar_can_msgs/msg/TUMEdgarWheelspeed"
    RESULT_TYPE = EdgarCanWheelspeedVwFeatures
    FEATURES = {
        "fl_wheelspeed": "fl_wheelspeed",
        "fr_wheelspeed": "fr_wheelspeed",
        "rl_wheelspeed": "rl_wheelspeed",
        "rr_wheelspeed": "rr_wheelspeed",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "fl_wheelspeed",
            "fr_wheelspeed",
            "rl_wheelspeed",
            "rr_wheelspeed",
        )
    )
    RECORD_FIELDS = frozenset(())
