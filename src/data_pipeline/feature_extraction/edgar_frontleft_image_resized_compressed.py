"""Camera features and optional RGB pictures/MP4 for /edgar/sensor/camera/basler/frontleft/image_resized_compressed."""
from dataclasses import dataclass

from ._camera import CameraFeatureExtractor, CameraFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarFrontleftImageResizedCompressedFeatures(CameraFeatures):
    """Sample-aligned metadata and requested media for this camera topic."""


class EdgarFrontleftImageResizedCompressed(CameraFeatureExtractor):
    """Extract metadata, last N RGB pictures, and/or a direct H.264 MP4."""

    TOPIC = "/edgar/sensor/camera/basler/frontleft/image_resized_compressed"
    RESULT_TYPE = EdgarFrontleftImageResizedCompressedFeatures
    VIDEO_NAME = "frontleft"
