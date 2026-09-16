"""Features from /edgar/can/traffic_signs.

Message schema: tum_edgar_can_msgs/msg/TUMEdgarTrafficSigns, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanTrafficSignsFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/traffic_signs."""


class EdgarCanTrafficSigns(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/can/traffic_signs"
    MESSAGE_TYPE = "tum_edgar_can_msgs/msg/TUMEdgarTrafficSigns"
    RESULT_TYPE = EdgarCanTrafficSignsFeatures
    FEATURES = {
        "traffic_sign_1_source": "traffic_sign_1.source",
        "traffic_sign_1_traffic_sign_code": "traffic_sign_1.traffic_sign_code",
        "traffic_sign_1_additional_sign_code": "traffic_sign_1.additional_sign_code",
        "traffic_sign_2_source": "traffic_sign_2.source",
        "traffic_sign_2_traffic_sign_code": "traffic_sign_2.traffic_sign_code",
        "traffic_sign_2_additional_sign_code": "traffic_sign_2.additional_sign_code",
        "traffic_sign_3_source": "traffic_sign_3.source",
        "traffic_sign_3_traffic_sign_code": "traffic_sign_3.traffic_sign_code",
        "traffic_sign_3_additional_sign_code": "traffic_sign_3.additional_sign_code",
        "traffic_sign_4_source": "traffic_sign_4.source",
        "traffic_sign_4_traffic_sign_code": "traffic_sign_4.traffic_sign_code",
        "traffic_sign_4_additional_sign_code": "traffic_sign_4.additional_sign_code",
        "traffic_sign_5_source": "traffic_sign_5.source",
        "traffic_sign_5_traffic_sign_code": "traffic_sign_5.traffic_sign_code",
        "traffic_sign_5_additional_sign_code": "traffic_sign_5.additional_sign_code",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(
        (
            "traffic_sign_1_source",
            "traffic_sign_1_traffic_sign_code",
            "traffic_sign_1_additional_sign_code",
            "traffic_sign_2_source",
            "traffic_sign_2_traffic_sign_code",
            "traffic_sign_2_additional_sign_code",
            "traffic_sign_3_source",
            "traffic_sign_3_traffic_sign_code",
            "traffic_sign_3_additional_sign_code",
            "traffic_sign_4_source",
            "traffic_sign_4_traffic_sign_code",
            "traffic_sign_4_additional_sign_code",
            "traffic_sign_5_source",
            "traffic_sign_5_traffic_sign_code",
            "traffic_sign_5_additional_sign_code",
        )
    )
