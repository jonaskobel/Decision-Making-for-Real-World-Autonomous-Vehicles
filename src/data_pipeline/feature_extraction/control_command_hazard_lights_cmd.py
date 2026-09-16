"""Features from /control/command/hazard_lights_cmd.

Message schema: autoware_vehicle_msgs/msg/HazardLightsCommand, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlCommandHazardLightsCmdFeatures(TopicFeatures):
    """Sample-aligned features for /control/command/hazard_lights_cmd."""


class ControlCommandHazardLightsCmd(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/command/hazard_lights_cmd"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/HazardLightsCommand"
    RESULT_TYPE = ControlCommandHazardLightsCmdFeatures
    FEATURES = {
        "command": "command",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("command",))
