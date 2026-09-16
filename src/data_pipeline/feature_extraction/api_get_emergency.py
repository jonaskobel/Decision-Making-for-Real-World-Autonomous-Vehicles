"""Features from /api/autoware/get/emergency.

Message schema: tier4_external_api_msgs/msg/Emergency, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ApiGetEmergencyFeatures(TopicFeatures):
    """Sample-aligned features for /api/autoware/get/emergency."""


class ApiGetEmergency(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/api/autoware/get/emergency"
    MESSAGE_TYPE = "tier4_external_api_msgs/msg/Emergency"
    RESULT_TYPE = ApiGetEmergencyFeatures
    FEATURES = {
        "emergency": "emergency",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("emergency",))
