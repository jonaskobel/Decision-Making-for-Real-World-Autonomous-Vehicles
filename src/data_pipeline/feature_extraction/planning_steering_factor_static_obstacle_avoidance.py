"""Features from /planning/steering_factor/static_obstacle_avoidance.

Message schema: autoware_adapi_v1_msgs/msg/SteeringFactorArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_steering_factors
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningSteeringFactorStaticObstacleAvoidanceFeatures(TopicFeatures):
    """Sample-aligned features for /planning/steering_factor/static_obstacle_avoidance."""


class PlanningSteeringFactorStaticObstacleAvoidance(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/planning/steering_factor/static_obstacle_avoidance"
    MESSAGE_TYPE = "autoware_adapi_v1_msgs/msg/SteeringFactorArray"
    RESULT_TYPE = PlanningSteeringFactorStaticObstacleAvoidanceFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "factor_count",
            "approaching_count",
            "turning_count",
            "left_count",
            "right_count",
            "straight_count",
        )
    )
    RECORD_FIELDS = frozenset(("factors",))

    def _extract_row(self, message):
        return extract_steering_factors(message)
