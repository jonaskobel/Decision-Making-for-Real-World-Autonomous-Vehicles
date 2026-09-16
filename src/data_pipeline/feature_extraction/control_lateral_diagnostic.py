"""Features from /control/trajectory_follower/lateral/diagnostic.

Message schema: tier4_debug_msgs/msg/Float32MultiArrayStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlLateralDiagnosticFeatures(TopicFeatures):
    """Sample-aligned features for /control/trajectory_follower/lateral/diagnostic."""


class ControlLateralDiagnostic(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/control/trajectory_follower/lateral/diagnostic"
    MESSAGE_TYPE = "tier4_debug_msgs/msg/Float32MultiArrayStamped"
    RESULT_TYPE = ControlLateralDiagnosticFeatures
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
