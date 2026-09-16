"""Features from /planning/cooperate_status/static_obstacle_avoidance_left.

Message schema: tier4_rtc_msgs/msg/CooperateStatusArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_cooperate_status
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningCooperateStatusStaticObstacleAvoidanceLeftFeatures(TopicFeatures):
    """Sample-aligned features for /planning/cooperate_status/static_obstacle_avoidance_left."""


class PlanningCooperateStatusStaticObstacleAvoidanceLeft(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/planning/cooperate_status/static_obstacle_avoidance_left"
    MESSAGE_TYPE = "tier4_rtc_msgs/msg/CooperateStatusArray"
    RESULT_TYPE = PlanningCooperateStatusStaticObstacleAvoidanceLeftFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "status_count",
            "safe_reported_count",
            "requested_count",
            "activated_count",
            "manual_mode_count",
            "waiting_for_execution_count",
        )
    )
    RECORD_FIELDS = frozenset(("statuses",))

    def _extract_row(self, message):
        return extract_cooperate_status(message)
