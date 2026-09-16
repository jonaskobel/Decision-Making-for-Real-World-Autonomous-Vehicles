"""Features from /localization/pose_estimator/points_aligned.

Message schema: sensor_msgs/msg/PointCloud2, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._sensor_features import extract_pointcloud
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class LocalizationPoseEstimatorPointsAlignedFeatures(TopicFeatures):
    """Sample-aligned features for /localization/pose_estimator/points_aligned."""


class LocalizationPoseEstimatorPointsAligned(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/localization/pose_estimator/points_aligned"
    MESSAGE_TYPE = "sensor_msgs/msg/PointCloud2"
    RESULT_TYPE = LocalizationPoseEstimatorPointsAlignedFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "width",
            "height",
            "point_count",
            "point_step",
            "row_step",
            "field_count",
            "payload_byte_count",
            "expected_payload_byte_count",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "is_organized",
            "is_dense",
            "is_bigendian",
            "fields",
            "fields_fit_point_step",
            "row_stride_consistent",
            "data_size_consistent",
        )
    )

    def _extract_row(self, message):
        return extract_pointcloud(message)
