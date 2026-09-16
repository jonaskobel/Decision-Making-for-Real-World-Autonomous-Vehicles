"""Features from /control/trajectory_follower/longitudinal/diagnostic.

Message schema: tier4_debug_msgs/msg/Float32MultiArrayStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlLongitudinalDiagnosticFeatures(TopicFeatures):
    """Sample-aligned features for /control/trajectory_follower/longitudinal/diagnostic."""


class ControlLongitudinalDiagnostic(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/trajectory_follower/longitudinal/diagnostic"
    MESSAGE_TYPE = "tier4_debug_msgs/msg/Float32MultiArrayStamped"
    RESULT_TYPE = ControlLongitudinalDiagnosticFeatures
    FEATURES = {
        "layout_dim": "layout.dim",
        "layout_data_offset": "layout.data_offset",
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(
        (
            "layout_dim",
            "layout_data_offset",
            "data",
        )
    )
