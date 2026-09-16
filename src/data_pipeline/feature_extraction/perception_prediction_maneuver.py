"""Features from /perception/object_recognition/prediction/maneuver.

Message schema: visualization_msgs/msg/MarkerArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_markers
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PerceptionPredictionManeuverFeatures(TopicFeatures):
    """Sample-aligned features for /perception/object_recognition/prediction/maneuver."""


class PerceptionPredictionManeuver(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/perception/object_recognition/prediction/maneuver"
    MESSAGE_TYPE = "visualization_msgs/msg/MarkerArray"
    RESULT_TYPE = PerceptionPredictionManeuverFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "marker_count",
            "add_or_modify_count",
            "delete_count",
            "delete_all_count",
            "text_marker_count",
            "point_count",
        )
    )
    RECORD_FIELDS = frozenset(("markers",))

    def _extract_row(self, message):
        return extract_markers(message)
