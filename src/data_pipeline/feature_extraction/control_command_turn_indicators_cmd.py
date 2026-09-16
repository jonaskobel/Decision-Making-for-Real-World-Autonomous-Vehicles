"""Features from /control/command/turn_indicators_cmd.

Message schema: autoware_vehicle_msgs/msg/TurnIndicatorsCommand, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlCommandTurnIndicatorsCmdFeatures(TopicFeatures):
    """Sample-aligned features for /control/command/turn_indicators_cmd."""


class ControlCommandTurnIndicatorsCmd(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/command/turn_indicators_cmd"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/TurnIndicatorsCommand"
    RESULT_TYPE = ControlCommandTurnIndicatorsCmdFeatures
    FEATURES = {
        "command": "command",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("command",))
