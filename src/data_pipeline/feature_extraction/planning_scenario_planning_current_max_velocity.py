"""Features from /planning/scenario_planning/current_max_velocity.

Message schema: tier4_planning_msgs/msg/VelocityLimit, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningScenarioPlanningCurrentMaxVelocityFeatures(TopicFeatures):
    """Sample-aligned features for /planning/scenario_planning/current_max_velocity."""


class PlanningScenarioPlanningCurrentMaxVelocity(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/planning/scenario_planning/current_max_velocity"
    MESSAGE_TYPE = "tier4_planning_msgs/msg/VelocityLimit"
    RESULT_TYPE = PlanningScenarioPlanningCurrentMaxVelocityFeatures
    FEATURES = {
        "max_velocity": "max_velocity",
        "use_constraints": "use_constraints",
        "constraints_max_acceleration": "constraints.max_acceleration",
        "constraints_min_acceleration": "constraints.min_acceleration",
        "constraints_max_jerk": "constraints.max_jerk",
        "constraints_min_jerk": "constraints.min_jerk",
        "sender": "sender",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "max_velocity",
            "constraints_max_acceleration",
            "constraints_min_acceleration",
            "constraints_max_jerk",
            "constraints_min_jerk",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "use_constraints",
            "sender",
        )
    )
