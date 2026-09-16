"""Features from /vehicle/status/steering_status.

Message schema: autoware_vehicle_msgs/msg/SteeringReport, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class VehicleStatusSteeringStatusFeatures(TopicFeatures):
    """Sample-aligned features for /vehicle/status/steering_status."""


class VehicleStatusSteeringStatus(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/vehicle/status/steering_status"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/SteeringReport"
    RESULT_TYPE = VehicleStatusSteeringStatusFeatures
    FEATURES = {
        "steering_tire_angle": "steering_tire_angle",
    }
    NUMERIC_FIELDS = frozenset(("steering_tire_angle",))
    RECORD_FIELDS = frozenset(())
