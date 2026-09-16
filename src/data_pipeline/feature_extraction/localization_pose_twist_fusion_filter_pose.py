"""Features from /localization/pose_twist_fusion_filter/pose.

Message schema: geometry_msgs/msg/PoseStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseTwistFusionFilterPoseFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_twist_fusion_filter/pose."""


class LocalizationPoseTwistFusionFilterPose(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_twist_fusion_filter/pose"
    MESSAGE_TYPE = "geometry_msgs/msg/PoseStamped"
    RESULT_TYPE = LocalizationPoseTwistFusionFilterPoseFeatures
    FEATURES = {
        "pose_position_x": "pose.position.x",
        "pose_position_y": "pose.position.y",
        "pose_position_z": "pose.position.z",
        "pose_orientation_x": "pose.orientation.x",
        "pose_orientation_y": "pose.orientation.y",
        "pose_orientation_z": "pose.orientation.z",
        "pose_orientation_w": "pose.orientation.w",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "pose_position_x",
            "pose_position_y",
            "pose_position_z",
            "pose_orientation_x",
            "pose_orientation_y",
            "pose_orientation_z",
            "pose_orientation_w",
        )
    )
    RECORD_FIELDS = frozenset(())
