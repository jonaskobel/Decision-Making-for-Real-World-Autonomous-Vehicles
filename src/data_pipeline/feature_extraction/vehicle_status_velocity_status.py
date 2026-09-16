"""Features from /vehicle/status/velocity_status.

Message schema: autoware_vehicle_msgs/msg/VelocityReport, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class VehicleStatusVelocityStatusFeatures(TopicFeatures):
    """Sample-aligned features for /vehicle/status/velocity_status."""


class VehicleStatusVelocityStatus(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/vehicle/status/velocity_status"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/VelocityReport"
    RESULT_TYPE = VehicleStatusVelocityStatusFeatures
    FEATURES = {
        "longitudinal_velocity": "longitudinal_velocity",
        "lateral_velocity": "lateral_velocity",
        "heading_rate": "heading_rate",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "longitudinal_velocity",
            "lateral_velocity",
            "heading_rate",
        )
    )
    RECORD_FIELDS = frozenset(())
