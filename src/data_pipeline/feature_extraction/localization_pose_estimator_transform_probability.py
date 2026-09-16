"""Features from /localization/pose_estimator/transform_probability.

Message schema: tier4_debug_msgs/msg/Float32Stamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseEstimatorTransformProbabilityFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_estimator/transform_probability."""


class LocalizationPoseEstimatorTransformProbability(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_estimator/transform_probability"
    MESSAGE_TYPE = "tier4_debug_msgs/msg/Float32Stamped"
    RESULT_TYPE = LocalizationPoseEstimatorTransformProbabilityFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(("data",))
    RECORD_FIELDS = frozenset(())
