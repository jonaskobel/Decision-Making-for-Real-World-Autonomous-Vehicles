"""Features from /control/trajectory_follower/longitudinal/stop_reason.

Message schema: visualization_msgs/msg/Marker, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_marker
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ControlLongitudinalStopReasonFeatures(TopicFeatures):
    """Sample-aligned features for /control/trajectory_follower/longitudinal/stop_reason."""


class ControlLongitudinalStopReason(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/control/trajectory_follower/longitudinal/stop_reason"
    MESSAGE_TYPE = "visualization_msgs/msg/Marker"
    RESULT_TYPE = ControlLongitudinalStopReasonFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "marker_count",
            "add_or_modify_count",
            "delete_count",
            "delete_all_count",
            "text_marker_count",
            "point_count",
        )
    )
    RECORD_FIELDS = frozenset(("markers",))

    def _extract_row(self, message):
        return extract_marker(message)
