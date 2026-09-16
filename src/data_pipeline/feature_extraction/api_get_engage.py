"""Features from /api/autoware/get/engage.

Message schema: autoware_vehicle_msgs/msg/Engage, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class ApiGetEngageFeatures(TopicFeatures):
    """Sample-aligned features for /api/autoware/get/engage."""


class ApiGetEngage(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/api/autoware/get/engage"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/Engage"
    RESULT_TYPE = ApiGetEngageFeatures
    FEATURES = {
        "engage": "engage",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("engage",))
