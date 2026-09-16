"""Features from /planning/scenario_planning/velocity_smoother/trajectory.

Message schema: autoware_planning_msgs/msg/Trajectory, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_trajectory
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningVelocitySmootherTrajectoryFeatures(TopicFeatures):
    """Sample-aligned features for /planning/scenario_planning/velocity_smoother/trajectory."""


class PlanningVelocitySmootherTrajectory(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/planning/scenario_planning/velocity_smoother/trajectory"
    MESSAGE_TYPE = "autoware_planning_msgs/msg/Trajectory"
    RESULT_TYPE = PlanningVelocitySmootherTrajectoryFeatures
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
            "last_time_from_start_s",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "frame_id",
            "points",
        )
    )

    def _extract_row(self, message):
        return extract_trajectory(message)
