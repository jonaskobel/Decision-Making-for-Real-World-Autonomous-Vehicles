"""Features from /localization/pose_estimator/pose_covariance_modifier_node/debug/gnss_position_stddev.

Message schema: std_msgs/msg/Float64, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationDebugGnssPositionStddevFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_estimator/pose_covariance_modifier_node/debug/gnss_position_stddev."""


class LocalizationDebugGnssPositionStddev(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/localization/pose_estimator/pose_covariance_modifier_node/debug/gnss_position_stddev"
    MESSAGE_TYPE = "std_msgs/msg/Float64"
    RESULT_TYPE = LocalizationDebugGnssPositionStddevFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(("data",))
    RECORD_FIELDS = frozenset(())
