"""Features from /control/command/gear_cmd.

Message schema: autoware_vehicle_msgs/msg/GearCommand, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlCommandGearCmdFeatures(TopicFeatures):
    """Sample-aligned features for /control/command/gear_cmd."""


class ControlCommandGearCmd(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/command/gear_cmd"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/GearCommand"
    RESULT_TYPE = ControlCommandGearCmdFeatures
    FEATURES = {
        "command": "command",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("command",))
