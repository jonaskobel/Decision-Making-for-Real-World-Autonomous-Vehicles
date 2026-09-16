"""Features from /edgar/sensor/camera/basler/frontcenterreal/image_resized_compressed.

Message schema: sensor_msgs/msg/CompressedImage, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._sensor_features import extract_compressed_image
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarFrontcenterrealImageResizedCompressedFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/sensor/camera/basler/frontcenterreal/image_resized_compressed."""


class EdgarFrontcenterrealImageResizedCompressed(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/edgar/sensor/camera/basler/frontcenterreal/image_resized_compressed"
    MESSAGE_TYPE = "sensor_msgs/msg/CompressedImage"
    RESULT_TYPE = EdgarFrontcenterrealImageResizedCompressedFeatures
    NUMERIC_FIELDS = frozenset(("payload_byte_count",))
    RECORD_FIELDS = frozenset(("format",))

    def _extract_row(self, message):
        return extract_compressed_image(message)
