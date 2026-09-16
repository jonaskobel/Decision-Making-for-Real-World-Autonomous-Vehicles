"""Camera features and optional RGB pictures/MP4 for /edgar/sensor/camera/basler/frontcenter/image_resized_long_compressed."""
from dataclasses import dataclass

from ._camera import CameraFeatureExtractor, CameraFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarFrontcenterImageResizedLongCompressedFeatures(CameraFeatures):
    """Sample-aligned metadata and requested media for this camera topic."""


class EdgarFrontcenterImageResizedLongCompressed(CameraFeatureExtractor):
    """Extract metadata, last N RGB pictures, and/or a direct H.264 MP4."""

    TOPIC = "/edgar/sensor/camera/basler/frontcenter/image_resized_long_compressed"
    RESULT_TYPE = EdgarFrontcenterImageResizedLongCompressedFeatures
    VIDEO_NAME = "frontcenter_long"
