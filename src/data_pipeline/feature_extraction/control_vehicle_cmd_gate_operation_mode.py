"""Features from /control/vehicle_cmd_gate/operation_mode.

Message schema: autoware_adapi_v1_msgs/msg/OperationModeState, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlVehicleCmdGateOperationModeFeatures(TopicFeatures):
    """Sample-aligned features for /control/vehicle_cmd_gate/operation_mode."""


class ControlVehicleCmdGateOperationMode(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/vehicle_cmd_gate/operation_mode"
    MESSAGE_TYPE = "autoware_adapi_v1_msgs/msg/OperationModeState"
    RESULT_TYPE = ControlVehicleCmdGateOperationModeFeatures
    FEATURES = {
        "mode": "mode",
        "is_autoware_control_enabled": "is_autoware_control_enabled",
        "is_in_transition": "is_in_transition",
        "is_stop_mode_available": "is_stop_mode_available",
        "is_autonomous_mode_available": "is_autonomous_mode_available",
        "is_local_mode_available": "is_local_mode_available",
        "is_remote_mode_available": "is_remote_mode_available",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(
        (
            "mode",
            "is_autoware_control_enabled",
            "is_in_transition",
            "is_stop_mode_available",
            "is_autonomous_mode_available",
            "is_local_mode_available",
            "is_remote_mode_available",
        )
    )
