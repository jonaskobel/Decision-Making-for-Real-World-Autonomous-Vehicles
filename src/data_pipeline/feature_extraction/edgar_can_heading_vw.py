"""Features from /edgar/can/heading_vw.

Message schema: tum_edgar_can_msgs/msg/TUMEdgarGPSHeading, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanHeadingVwFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/heading_vw."""


class EdgarCanHeadingVw(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/heading_vw"
    MESSAGE_TYPE = "tum_edgar_can_msgs/msg/TUMEdgarGPSHeading"
    RESULT_TYPE = EdgarCanHeadingVwFeatures
    FEATURES = {
        "heading_direction": "heading_direction",
    }
    NUMERIC_FIELDS = frozenset(("heading_direction",))
    RECORD_FIELDS = frozenset(())
