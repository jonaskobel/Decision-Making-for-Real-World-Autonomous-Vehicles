"""Features from /planning/velocity_factors/static_obstacle_avoidance.

Message schema: autoware_adapi_v1_msgs/msg/VelocityFactorArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_velocity_factors
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningVelocityFactorsStaticObstacleAvoidanceFeatures(TopicFeatures):
    """Sample-aligned features for /planning/velocity_factors/static_obstacle_avoidance."""


class PlanningVelocityFactorsStaticObstacleAvoidance(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/planning/velocity_factors/static_obstacle_avoidance"
    MESSAGE_TYPE = "autoware_adapi_v1_msgs/msg/VelocityFactorArray"
    RESULT_TYPE = PlanningVelocityFactorsStaticObstacleAvoidanceFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "factor_count",
            "approaching_count",
            "stopped_count",
            "nearest_nonnegative_factor_distance_m",
        )
    )
    RECORD_FIELDS = frozenset(("factors",))

    def _extract_row(self, message):
        return extract_velocity_factors(message)
