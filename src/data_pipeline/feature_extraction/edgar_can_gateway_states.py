"""Features from /edgar/can/gateway_states.

Message schema: tum_edgar_can_msgs/msg/TUMEdgarGatewayStates, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanGatewayStatesFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/gateway_states."""


class EdgarCanGatewayStates(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/gateway_states"
    MESSAGE_TYPE = "tum_edgar_can_msgs/msg/TUMEdgarGatewayStates"
    RESULT_TYPE = EdgarCanGatewayStatesFeatures
    FEATURES = {
        "ignition": "ignition",
        "hdm_state": "hdm_state",
        "thi_state": "thi_state",
        "si_state": "si_state",
        "vi_state": "vi_state",
        "gi_state": "gi_state",
        "gw_state": "gw_state",
        "ai_state": "ai_state",
        "ebi_state": "ebi_state",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(
        (
            "ignition",
            "hdm_state",
            "thi_state",
            "si_state",
            "vi_state",
            "gi_state",
            "gw_state",
            "ai_state",
            "ebi_state",
        )
    )
