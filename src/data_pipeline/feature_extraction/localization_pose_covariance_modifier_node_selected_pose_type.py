"""Features from /localization/pose_estimator/pose_covariance_modifier_node/selected_pose_type.

Message schema: std_msgs/msg/String, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseCovarianceModifierNodeSelectedPoseTypeFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_estimator/pose_covariance_modifier_node/selected_pose_type."""


class LocalizationPoseCovarianceModifierNodeSelectedPoseType(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = (
        "/localization/pose_estimator/pose_covariance_modifier_node/selected_pose_type"
    )
    MESSAGE_TYPE = "std_msgs/msg/String"
    RESULT_TYPE = LocalizationPoseCovarianceModifierNodeSelectedPoseTypeFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("data",))
