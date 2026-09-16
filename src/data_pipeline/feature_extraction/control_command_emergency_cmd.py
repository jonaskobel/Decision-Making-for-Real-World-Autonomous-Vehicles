"""Features from /control/command/emergency_cmd.

Message schema: tier4_vehicle_msgs/msg/VehicleEmergencyStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlCommandEmergencyCmdFeatures(TopicFeatures):
    """Sample-aligned features for /control/command/emergency_cmd."""


class ControlCommandEmergencyCmd(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/command/emergency_cmd"
    MESSAGE_TYPE = "tier4_vehicle_msgs/msg/VehicleEmergencyStamped"
    RESULT_TYPE = ControlCommandEmergencyCmdFeatures
    FEATURES = {
        "emergency": "emergency",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("emergency",))
