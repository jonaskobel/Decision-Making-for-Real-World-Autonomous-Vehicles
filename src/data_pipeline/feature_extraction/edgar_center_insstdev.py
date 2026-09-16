"""Features from /edgar/sensor/gnss/novatel/center/insstdev.

Message schema: novatel_oem7_msgs/msg/INSSTDEV, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCenterInsstdevFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/sensor/gnss/novatel/center/insstdev."""


class EdgarCenterInsstdev(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/sensor/gnss/novatel/center/insstdev"
    MESSAGE_TYPE = "novatel_oem7_msgs/msg/INSSTDEV"
    RESULT_TYPE = EdgarCenterInsstdevFeatures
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
        "latitude_stdev": "latitude_stdev",
        "longitude_stdev": "longitude_stdev",
        "height_stdev": "height_stdev",
        "north_velocity_stdev": "north_velocity_stdev",
        "east_velocity_stdev": "east_velocity_stdev",
        "up_velocity_stdev": "up_velocity_stdev",
        "roll_stdev": "roll_stdev",
        "pitch_stdev": "pitch_stdev",
        "azimuth_stdev": "azimuth_stdev",
        "ext_sol_status_status": "ext_sol_status.status",
        "time_since_last_update": "time_since_last_update",
        "reserved1": "reserved1",
        "reserved2": "reserved2",
        "reserved3": "reserved3",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "nov_header_idle_time",
            "latitude_stdev",
            "longitude_stdev",
            "height_stdev",
            "north_velocity_stdev",
            "east_velocity_stdev",
            "up_velocity_stdev",
            "roll_stdev",
            "pitch_stdev",
            "azimuth_stdev",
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
            "ext_sol_status_status",
            "time_since_last_update",
            "reserved1",
            "reserved2",
            "reserved3",
        )
    )
