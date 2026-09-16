"""Features from /localization/pose_estimator/initial_to_result_distance_new.

Message schema: tier4_debug_msgs/msg/Float32Stamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseEstimatorInitialToResultDistanceNewFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_estimator/initial_to_result_distance_new."""


class LocalizationPoseEstimatorInitialToResultDistanceNew(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_estimator/initial_to_result_distance_new"
    MESSAGE_TYPE = "tier4_debug_msgs/msg/Float32Stamped"
    RESULT_TYPE = LocalizationPoseEstimatorInitialToResultDistanceNewFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(("data",))
    RECORD_FIELDS = frozenset(())
