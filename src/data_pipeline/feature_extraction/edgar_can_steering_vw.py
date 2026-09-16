"""Features from /edgar/can/steering_vw.

Message schema: tum_edgar_can_msgs/msg/TUMEdgarSteering, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanSteeringVwFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/steering_vw."""


class EdgarCanSteeringVw(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/steering_vw"
    MESSAGE_TYPE = "tum_edgar_can_msgs/msg/TUMEdgarSteering"
    RESULT_TYPE = EdgarCanSteeringVwFeatures
    FEATURES = {
        "steering_wheel_curvature": "steering_wheel_curvature",
        "steering_wheel_torque": "steering_wheel_torque",
        "steering_wheel_angle": "steering_wheel_angle",
        "steering_wheel_speed": "steering_wheel_speed",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "steering_wheel_curvature",
            "steering_wheel_torque",
            "steering_wheel_angle",
            "steering_wheel_speed",
        )
    )
    RECORD_FIELDS = frozenset(())
