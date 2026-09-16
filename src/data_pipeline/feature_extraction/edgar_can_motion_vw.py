"""Features from /edgar/can/motion_vw.

Message schema: tum_edgar_can_msgs/msg/TUMEdgarMotion, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanMotionVwFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/motion_vw."""


class EdgarCanMotionVw(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/motion_vw"
    MESSAGE_TYPE = "tum_edgar_can_msgs/msg/TUMEdgarMotion"
    RESULT_TYPE = EdgarCanMotionVwFeatures
    FEATURES = {
        "yaw_rate": "yaw_rate",
        "longitudinal_acceleration": "longitudinal_acceleration",
        "lateral_acceleration": "lateral_acceleration",
        "vehicle_velocity": "vehicle_velocity",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "yaw_rate",
            "longitudinal_acceleration",
            "lateral_acceleration",
            "vehicle_velocity",
        )
    )
    RECORD_FIELDS = frozenset(())
