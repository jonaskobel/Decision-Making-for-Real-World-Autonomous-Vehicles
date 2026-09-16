"""Features from /sensing/gnss/fixed.

Message schema: tier4_debug_msgs/msg/BoolStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class SensingGnssFixedFeatures(TopicFeatures):
    """Sample-aligned features for /sensing/gnss/fixed."""


class SensingGnssFixed(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/sensing/gnss/fixed"
    MESSAGE_TYPE = "tier4_debug_msgs/msg/BoolStamped"
    RESULT_TYPE = SensingGnssFixedFeatures
    FEATURES = {
        "data": "data",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("data",))
