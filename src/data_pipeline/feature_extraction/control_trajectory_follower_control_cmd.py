"""Features from /control/trajectory_follower/control_cmd.

Message schema: autoware_control_msgs/msg/Control, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlTrajectoryFollowerControlCmdFeatures(TopicFeatures):
    """Sample-aligned features for /control/trajectory_follower/control_cmd."""


class ControlTrajectoryFollowerControlCmd(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/trajectory_follower/control_cmd"
    MESSAGE_TYPE = "autoware_control_msgs/msg/Control"
    RESULT_TYPE = ControlTrajectoryFollowerControlCmdFeatures
    FEATURES = {
        "control_time": "control_time",
        "lateral_stamp": "lateral.stamp",
        "lateral_control_time": "lateral.control_time",
        "lateral_steering_tire_angle": "lateral.steering_tire_angle",
        "lateral_steering_tire_rotation_rate": "lateral.steering_tire_rotation_rate",
        "lateral_is_defined_steering_tire_rotation_rate": "lateral.is_defined_steering_tire_rotation_rate",
        "longitudinal_stamp": "longitudinal.stamp",
        "longitudinal_control_time": "longitudinal.control_time",
        "longitudinal_velocity": "longitudinal.velocity",
        "longitudinal_acceleration": "longitudinal.acceleration",
        "longitudinal_jerk": "longitudinal.jerk",
        "longitudinal_is_defined_acceleration": "longitudinal.is_defined_acceleration",
        "longitudinal_is_defined_jerk": "longitudinal.is_defined_jerk",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "lateral_steering_tire_angle",
            "lateral_steering_tire_rotation_rate",
            "longitudinal_velocity",
            "longitudinal_acceleration",
            "longitudinal_jerk",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "control_time",
            "lateral_stamp",
            "lateral_control_time",
            "lateral_is_defined_steering_tire_rotation_rate",
            "longitudinal_stamp",
            "longitudinal_control_time",
            "longitudinal_is_defined_acceleration",
            "longitudinal_is_defined_jerk",
        )
    )
