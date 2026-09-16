"""Features from /localization/pose_twist_fusion_filter/kinematic_state.

Message schema: nav_msgs/msg/Odometry, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseTwistFusionFilterKinematicStateFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_twist_fusion_filter/kinematic_state."""


class LocalizationPoseTwistFusionFilterKinematicState(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_twist_fusion_filter/kinematic_state"
    MESSAGE_TYPE = "nav_msgs/msg/Odometry"
    RESULT_TYPE = LocalizationPoseTwistFusionFilterKinematicStateFeatures
    FEATURES = {
        "child_frame_id": "child_frame_id",
        "pose_pose_position_x": "pose.pose.position.x",
        "pose_pose_position_y": "pose.pose.position.y",
        "pose_pose_position_z": "pose.pose.position.z",
        "pose_pose_orientation_x": "pose.pose.orientation.x",
        "pose_pose_orientation_y": "pose.pose.orientation.y",
        "pose_pose_orientation_z": "pose.pose.orientation.z",
        "pose_pose_orientation_w": "pose.pose.orientation.w",
        "pose_covariance": "pose.covariance",
        "twist_twist_linear_x": "twist.twist.linear.x",
        "twist_twist_linear_y": "twist.twist.linear.y",
        "twist_twist_linear_z": "twist.twist.linear.z",
        "twist_twist_angular_x": "twist.twist.angular.x",
        "twist_twist_angular_y": "twist.twist.angular.y",
        "twist_twist_angular_z": "twist.twist.angular.z",
        "twist_covariance": "twist.covariance",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "pose_pose_position_x",
            "pose_pose_position_y",
            "pose_pose_position_z",
            "pose_pose_orientation_x",
            "pose_pose_orientation_y",
            "pose_pose_orientation_z",
            "pose_pose_orientation_w",
            "twist_twist_linear_x",
            "twist_twist_linear_y",
            "twist_twist_linear_z",
            "twist_twist_angular_x",
            "twist_twist_angular_y",
            "twist_twist_angular_z",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "child_frame_id",
            "pose_covariance",
            "twist_covariance",
        )
    )
