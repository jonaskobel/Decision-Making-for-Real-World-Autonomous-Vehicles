"""Features from /sensing/imu/imu_data.

Message schema: sensor_msgs/msg/Imu, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._sensor_features import extract_imu
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class SensingImuImuDataFeatures(TopicFeatures):
    """Sample-aligned features for /sensing/imu/imu_data."""


class SensingImuImuData(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/sensing/imu/imu_data"
    MESSAGE_TYPE = "sensor_msgs/msg/Imu"
    RESULT_TYPE = SensingImuImuDataFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "orientation_x",
            "orientation_y",
            "orientation_z",
            "orientation_w",
            "angular_velocity_x",
            "angular_velocity_y",
            "angular_velocity_z",
            "linear_acceleration_x",
            "linear_acceleration_y",
            "linear_acceleration_z",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "orientation_available",
            "orientation_covariance",
            "orientation_covariance_known",
            "angular_velocity_available",
            "angular_velocity_covariance",
            "angular_velocity_covariance_known",
            "linear_acceleration_available",
            "linear_acceleration_covariance",
            "linear_acceleration_covariance_known",
        )
    )

    def _extract_row(self, message):
        return extract_imu(message)
