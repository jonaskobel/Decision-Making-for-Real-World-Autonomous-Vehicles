"""Features from /localization/pose_estimator/iteration_num.

Message schema: tier4_debug_msgs/msg/Int32Stamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseEstimatorIterationNumFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_estimator/iteration_num."""


class LocalizationPoseEstimatorIterationNum(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_estimator/iteration_num"
    MESSAGE_TYPE = "tier4_debug_msgs/msg/Int32Stamped"
    RESULT_TYPE = LocalizationPoseEstimatorIterationNumFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("data",))
