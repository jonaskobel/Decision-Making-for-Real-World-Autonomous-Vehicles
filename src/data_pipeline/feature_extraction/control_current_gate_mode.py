"""Features from /control/current_gate_mode.

Message schema: tier4_control_msgs/msg/GateMode, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlCurrentGateModeFeatures(TopicFeatures):
    """Sample-aligned features for /control/current_gate_mode."""


class ControlCurrentGateMode(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/current_gate_mode"
    MESSAGE_TYPE = "tier4_control_msgs/msg/GateMode"
    RESULT_TYPE = ControlCurrentGateModeFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("data",))
