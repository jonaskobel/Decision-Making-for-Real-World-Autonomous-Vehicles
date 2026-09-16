"""Features from /vehicle/status/gear_status.

Message schema: autoware_vehicle_msgs/msg/GearReport, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class VehicleStatusGearStatusFeatures(TopicFeatures):
    """Sample-aligned features for /vehicle/status/gear_status."""


class VehicleStatusGearStatus(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/vehicle/status/gear_status"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/GearReport"
    RESULT_TYPE = VehicleStatusGearStatusFeatures
    FEATURES = {
        "report": "report",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(("report",))
