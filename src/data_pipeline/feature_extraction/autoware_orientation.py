"""Features from /autoware_orientation.

Message schema: autoware_sensing_msgs/msg/GnssInsOrientationStamped, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class AutowareOrientationFeatures(TopicFeatures):
    """Sample-aligned features for /autoware_orientation."""


class AutowareOrientation(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/autoware_orientation"
    MESSAGE_TYPE = "autoware_sensing_msgs/msg/GnssInsOrientationStamped"
    RESULT_TYPE = AutowareOrientationFeatures
    FEATURES = {
        "orientation_orientation_x": "orientation.orientation.x",
        "orientation_orientation_y": "orientation.orientation.y",
        "orientation_orientation_z": "orientation.orientation.z",
        "orientation_orientation_w": "orientation.orientation.w",
        "orientation_rmse_rotation_x": "orientation.rmse_rotation_x",
        "orientation_rmse_rotation_y": "orientation.rmse_rotation_y",
        "orientation_rmse_rotation_z": "orientation.rmse_rotation_z",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "orientation_orientation_x",
            "orientation_orientation_y",
            "orientation_orientation_z",
            "orientation_orientation_w",
            "orientation_rmse_rotation_x",
            "orientation_rmse_rotation_y",
            "orientation_rmse_rotation_z",
        )
    )
    RECORD_FIELDS = frozenset(())
