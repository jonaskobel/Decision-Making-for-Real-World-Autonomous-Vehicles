"""Features from /control/shift_decider/gear_cmd.

Message schema: autoware_vehicle_msgs/msg/GearCommand, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlShiftDeciderGearCmdFeatures(TopicFeatures):
    """Sample-aligned features for /control/shift_decider/gear_cmd."""


class ControlShiftDeciderGearCmd(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/shift_decider/gear_cmd"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/GearCommand"
    RESULT_TYPE = ControlShiftDeciderGearCmdFeatures
    FEATURES = {
        "command": "command",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("command",))
