"""Features from /edgar/sensor/gnss/novatel/center/inspva.

Message schema: novatel_oem7_msgs/msg/INSPVA, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCenterInspvaFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/sensor/gnss/novatel/center/inspva."""


class EdgarCenterInspva(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/sensor/gnss/novatel/center/inspva"
    MESSAGE_TYPE = "novatel_oem7_msgs/msg/INSPVA"
    RESULT_TYPE = EdgarCenterInspvaFeatures
    FEATURES = {
        "nov_header_message_name": "nov_header.message_name",
        "nov_header_message_id": "nov_header.message_id",
        "nov_header_message_type": "nov_header.message_type",
        "nov_header_sequence_number": "nov_header.sequence_number",
        "nov_header_time_status": "nov_header.time_status",
        "nov_header_gps_week_number": "nov_header.gps_week_number",
        "nov_header_gps_week_milliseconds": "nov_header.gps_week_milliseconds",
        "nov_header_receiver_status": "nov_header.receiver_status",
        "nov_header_idle_time": "nov_header.idle_time",
        "latitude": "latitude",
        "longitude": "longitude",
        "height": "height",
        "north_velocity": "north_velocity",
        "east_velocity": "east_velocity",
        "up_velocity": "up_velocity",
        "roll": "roll",
        "pitch": "pitch",
        "azimuth": "azimuth",
        "status_status": "status.status",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "nov_header_idle_time",
            "latitude",
            "longitude",
            "height",
            "north_velocity",
            "east_velocity",
            "up_velocity",
            "roll",
            "pitch",
            "azimuth",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "nov_header_message_name",
            "nov_header_message_id",
            "nov_header_message_type",
            "nov_header_sequence_number",
            "nov_header_time_status",
            "nov_header_gps_week_number",
            "nov_header_gps_week_milliseconds",
            "nov_header_receiver_status",
            "status_status",
        )
    )
