"""Features from /localization/pose_twist_fusion_filter/twist_with_covariance.

Message schema: geometry_msgs/msg/TwistWithCovarianceStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseTwistFusionFilterTwistWithCovarianceFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_twist_fusion_filter/twist_with_covariance."""


class LocalizationPoseTwistFusionFilterTwistWithCovariance(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_twist_fusion_filter/twist_with_covariance"
    MESSAGE_TYPE = "geometry_msgs/msg/TwistWithCovarianceStamped"
    RESULT_TYPE = LocalizationPoseTwistFusionFilterTwistWithCovarianceFeatures
    FEATURES = {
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
            "twist_twist_linear_x",
            "twist_twist_linear_y",
            "twist_twist_linear_z",
            "twist_twist_angular_x",
            "twist_twist_angular_y",
            "twist_twist_angular_z",
        )
    )
    RECORD_FIELDS = frozenset(("twist_covariance",))
