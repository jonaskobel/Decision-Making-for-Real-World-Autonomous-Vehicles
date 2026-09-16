"""Features from /localization/acceleration.

Message schema: geometry_msgs/msg/AccelWithCovarianceStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationAccelerationFeatures(TopicFeatures):
    """Sample-aligned features for /localization/acceleration."""


class LocalizationAcceleration(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/acceleration"
    MESSAGE_TYPE = "geometry_msgs/msg/AccelWithCovarianceStamped"
    RESULT_TYPE = LocalizationAccelerationFeatures
    FEATURES = {
        "accel_accel_linear_x": "accel.accel.linear.x",
        "accel_accel_linear_y": "accel.accel.linear.y",
        "accel_accel_linear_z": "accel.accel.linear.z",
        "accel_accel_angular_x": "accel.accel.angular.x",
        "accel_accel_angular_y": "accel.accel.angular.y",
        "accel_accel_angular_z": "accel.accel.angular.z",
        "accel_covariance": "accel.covariance",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "accel_accel_linear_x",
            "accel_accel_linear_y",
            "accel_accel_linear_z",
            "accel_accel_angular_x",
            "accel_accel_angular_y",
            "accel_accel_angular_z",
        )
    )
    RECORD_FIELDS = frozenset(("accel_covariance",))
