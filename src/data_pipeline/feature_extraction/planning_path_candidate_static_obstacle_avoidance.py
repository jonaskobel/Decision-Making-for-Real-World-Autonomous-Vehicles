"""Features from /planning/path_candidate/static_obstacle_avoidance.

Message schema: autoware_planning_msgs/msg/Path, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_path
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningPathCandidateStaticObstacleAvoidanceFeatures(TopicFeatures):
    """Sample-aligned features for /planning/path_candidate/static_obstacle_avoidance."""


class PlanningPathCandidateStaticObstacleAvoidance(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/planning/path_candidate/static_obstacle_avoidance"
    MESSAGE_TYPE = "autoware_planning_msgs/msg/Path"
    RESULT_TYPE = PlanningPathCandidateStaticObstacleAvoidanceFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "point_count",
            "length_m",
            "min_longitudinal_velocity_mps",
            "max_longitudinal_velocity_mps",
            "reverse_velocity_point_count",
            "first_stop_path_distance_m",
            "first_stop_point_index",
            "stop_speed_threshold_mps",
            "left_bound_point_count",
            "right_bound_point_count",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "frame_id",
            "points",
            "left_bound",
            "right_bound",
        )
    )

    def _extract_row(self, message):
        return extract_path(message)
