"""Features from /perception/object_recognition/detection/bevfusion/validation/objects.

Message schema: autoware_perception_msgs/msg/DetectedObjects, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_detected_objects
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PerceptionValidationObjectsFeatures(TopicFeatures):
    """Sample-aligned features for /perception/object_recognition/detection/bevfusion/validation/objects."""


class PerceptionValidationObjects(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/perception/object_recognition/detection/bevfusion/validation/objects"
    MESSAGE_TYPE = "autoware_perception_msgs/msg/DetectedObjects"
    RESULT_TYPE = PerceptionValidationObjectsFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "object_count",
            "velocity_valid_count",
            "velocity_unavailable_count",
            "moving_count",
            "low_speed_count",
            "moving_speed_threshold_mps",
            "max_speed_xy_mps",
            "min_existence_probability",
            "mean_existence_probability",
            "unclassified_count",
            "other_class_count",
            "unknown_count",
            "car_count",
            "truck_count",
            "bus_count",
            "trailer_count",
            "motorcycle_count",
            "bicycle_count",
            "pedestrian_count",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "frame_id",
            "objects",
        )
    )

    def _extract_row(self, message):
        return extract_detected_objects(message)
