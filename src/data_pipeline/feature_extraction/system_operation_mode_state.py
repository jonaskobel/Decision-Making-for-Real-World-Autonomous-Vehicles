"""Features from /system/operation_mode/state.

Message schema: autoware_adapi_v1_msgs/msg/OperationModeState, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class SystemOperationModeStateFeatures(TopicFeatures):
    """Sample-aligned features for /system/operation_mode/state."""


class SystemOperationModeState(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/system/operation_mode/state"
    MESSAGE_TYPE = "autoware_adapi_v1_msgs/msg/OperationModeState"
    RESULT_TYPE = SystemOperationModeStateFeatures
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
