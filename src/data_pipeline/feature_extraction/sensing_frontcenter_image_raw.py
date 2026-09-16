"""Features from /sensing/camera/frontcenter/image_raw.

Message schema: sensor_msgs/msg/Image, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._sensor_features import extract_image
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class SensingFrontcenterImageRawFeatures(TopicFeatures):
    """Sample-aligned features for /sensing/camera/frontcenter/image_raw."""


class SensingFrontcenterImageRaw(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/sensing/camera/frontcenter/image_raw"
    MESSAGE_TYPE = "sensor_msgs/msg/Image"
    RESULT_TYPE = SensingFrontcenterImageRawFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "width",
            "height",
            "step",
            "payload_byte_count",
            "expected_payload_byte_count",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "encoding",
            "is_bigendian",
            "data_size_consistent",
        )
    )

    def _extract_row(self, message):
        return extract_image(message)
