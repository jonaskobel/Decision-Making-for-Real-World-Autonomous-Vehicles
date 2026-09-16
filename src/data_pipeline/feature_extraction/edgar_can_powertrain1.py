"""Features from /edgar/can/powertrain1.

Message schema: tum_edgar_can_msgs/msg/TUMEdgarPowertrain1, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanPowertrain1Features(TopicFeatures):
    """Sample-aligned features for /edgar/can/powertrain1."""


class EdgarCanPowertrain1(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/powertrain1"
    MESSAGE_TYPE = "tum_edgar_can_msgs/msg/TUMEdgarPowertrain1"
    RESULT_TYPE = EdgarCanPowertrain1Features
    FEATURES = {
        "gear": "gear",
        "throttle_pedal_pos": "throttle_pedal_pos",
        "engine_speed": "engine_speed",
        "actual_torque_engine": "actual_torque_engine",
        "engine_running": "engine_running",
        "requested_torque_engine": "requested_torque_engine",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "throttle_pedal_pos",
            "engine_speed",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "gear",
            "actual_torque_engine",
            "engine_running",
            "requested_torque_engine",
        )
    )
