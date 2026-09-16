"""Features from /api/external/get/rtc_status.

Message schema: tier4_rtc_msgs/msg/CooperateStatusArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_cooperate_status
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ApiGetRtcStatusFeatures(TopicFeatures):
    """Sample-aligned features for /api/external/get/rtc_status."""


class ApiGetRtcStatus(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/api/external/get/rtc_status"
    MESSAGE_TYPE = "tier4_rtc_msgs/msg/CooperateStatusArray"
    RESULT_TYPE = ApiGetRtcStatusFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "status_count",
            "safe_reported_count",
            "requested_count",
            "activated_count",
            "manual_mode_count",
            "waiting_for_execution_count",
        )
    )
    RECORD_FIELDS = frozenset(("statuses",))

    def _extract_row(self, message):
        return extract_cooperate_status(message)
