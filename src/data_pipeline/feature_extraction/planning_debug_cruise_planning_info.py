"""Features from /planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/cruise_planning_info.

Message schema: tier4_debug_msgs/msg/Float32MultiArrayStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PlanningDebugCruisePlanningInfoFeatures(TopicFeatures):
    """Sample-aligned features for /planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/cruise_planning_info."""


class PlanningDebugCruisePlanningInfo(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/cruise_planning_info"
    MESSAGE_TYPE = "tier4_debug_msgs/msg/Float32MultiArrayStamped"
    RESULT_TYPE = PlanningDebugCruisePlanningInfoFeatures
    FEATURES = {
        "layout_dim": "layout.dim",
        "layout_data_offset": "layout.data_offset",
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(
        (
            "layout_dim",
            "layout_data_offset",
            "data",
        )
    )
