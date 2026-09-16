"""Camera features and optional RGB pictures/MP4 for /edgar/sensor/camera/basler/rearcenter/image_resized_compressed."""
from dataclasses import dataclass

from ._camera import CameraFeatureExtractor, CameraFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarRearcenterImageResizedCompressedFeatures(CameraFeatures):
    """Sample-aligned metadata and requested media for this camera topic."""


class EdgarRearcenterImageResizedCompressed(CameraFeatureExtractor):
    """Extract metadata, last N RGB pictures, and/or a direct H.264 MP4."""

    TOPIC = "/edgar/sensor/camera/basler/rearcenter/image_resized_compressed"
    RESULT_TYPE = EdgarRearcenterImageResizedCompressedFeatures
    VIDEO_NAME = "rearcenter"
