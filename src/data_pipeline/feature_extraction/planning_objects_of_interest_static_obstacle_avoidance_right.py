"""Features from /planning/debug/objects_of_interest/static_obstacle_avoidance_right.

Message schema: visualization_msgs/msg/MarkerArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_markers
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningObjectsOfInterestStaticObstacleAvoidanceRightFeatures(TopicFeatures):
    """Sample-aligned features for /planning/debug/objects_of_interest/static_obstacle_avoidance_right."""


class PlanningObjectsOfInterestStaticObstacleAvoidanceRight(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/planning/debug/objects_of_interest/static_obstacle_avoidance_right"
    MESSAGE_TYPE = "visualization_msgs/msg/MarkerArray"
    RESULT_TYPE = PlanningObjectsOfInterestStaticObstacleAvoidanceRightFeatures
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
