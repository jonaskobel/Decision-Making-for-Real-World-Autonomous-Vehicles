"""Features from /edgar/sensor/camera/basler/rearright/camera_info.

Message schema: sensor_msgs/msg/CameraInfo, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._sensor_features import extract_camera_info
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarRearrightCameraInfoFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/sensor/camera/basler/rearright/camera_info."""


class EdgarRearrightCameraInfo(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/edgar/sensor/camera/basler/rearright/camera_info"
    MESSAGE_TYPE = "sensor_msgs/msg/CameraInfo"
    RESULT_TYPE = EdgarRearrightCameraInfoFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "width",
            "height",
            "fx",
            "fy",
            "cx",
            "cy",
            "binning_x",
            "binning_y",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "distortion_model",
            "is_calibrated",
            "k",
            "r",
            "p",
            "d",
            "roi",
        )
    )

    def _extract_row(self, message):
        return extract_camera_info(message)
