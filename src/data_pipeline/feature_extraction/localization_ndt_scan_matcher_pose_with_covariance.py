"""Features from /localization/pose_estimator/ndt_scan_matcher/pose_with_covariance.

Message schema: geometry_msgs/msg/PoseWithCovarianceStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationNdtScanMatcherPoseWithCovarianceFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_estimator/ndt_scan_matcher/pose_with_covariance."""


class LocalizationNdtScanMatcherPoseWithCovariance(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_estimator/ndt_scan_matcher/pose_with_covariance"
    MESSAGE_TYPE = "geometry_msgs/msg/PoseWithCovarianceStamped"
    RESULT_TYPE = LocalizationNdtScanMatcherPoseWithCovarianceFeatures
    FEATURES = {
        "pose_pose_position_x": "pose.pose.position.x",
        "pose_pose_position_y": "pose.pose.position.y",
        "pose_pose_position_z": "pose.pose.position.z",
        "pose_pose_orientation_x": "pose.pose.orientation.x",
        "pose_pose_orientation_y": "pose.pose.orientation.y",
        "pose_pose_orientation_z": "pose.pose.orientation.z",
        "pose_pose_orientation_w": "pose.pose.orientation.w",
        "pose_covariance": "pose.covariance",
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
        )
    )
    RECORD_FIELDS = frozenset(("pose_covariance",))
