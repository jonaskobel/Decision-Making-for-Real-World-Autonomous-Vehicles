"""Features from /planning/auto_mode_status/static_obstacle_avoidance_right.

Message schema: tier4_rtc_msgs/msg/AutoModeStatus, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningAutoModeStatusStaticObstacleAvoidanceRightFeatures(TopicFeatures):
    """Sample-aligned features for /planning/auto_mode_status/static_obstacle_avoidance_right."""


class PlanningAutoModeStatusStaticObstacleAvoidanceRight(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/planning/auto_mode_status/static_obstacle_avoidance_right"
    MESSAGE_TYPE = "tier4_rtc_msgs/msg/AutoModeStatus"
    RESULT_TYPE = PlanningAutoModeStatusStaticObstacleAvoidanceRightFeatures
    FEATURES = {
        "module_type": "module.type",
        "is_auto_mode": "is_auto_mode",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(
        (
            "module_type",
            "is_auto_mode",
        )
    )
