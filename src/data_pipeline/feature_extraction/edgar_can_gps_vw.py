"""Features from /edgar/can/gps_vw.

Message schema: sensor_msgs/msg/NavSatFix, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._sensor_features import extract_nav_sat_fix
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCanGpsVwFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/can/gps_vw."""


class EdgarCanGpsVw(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/edgar/can/gps_vw"
    MESSAGE_TYPE = "sensor_msgs/msg/NavSatFix"
    RESULT_TYPE = EdgarCanGpsVwFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "latitude",
            "longitude",
            "altitude",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "status",
            "service",
            "has_fix",
            "position_covariance_type",
            "position_covariance_known",
            "position_covariance",
        )
    )

    def _extract_row(self, message):
        return extract_nav_sat_fix(message)
