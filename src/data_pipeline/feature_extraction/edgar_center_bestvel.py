"""Features from /edgar/sensor/gnss/novatel/center/bestvel.

Message schema: novatel_oem7_msgs/msg/BESTVEL, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCenterBestvelFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/sensor/gnss/novatel/center/bestvel."""


class EdgarCenterBestvel(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/sensor/gnss/novatel/center/bestvel"
    MESSAGE_TYPE = "novatel_oem7_msgs/msg/BESTVEL"
    RESULT_TYPE = EdgarCenterBestvelFeatures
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
        "sol_status_status": "sol_status.status",
        "vel_type_type": "vel_type.type",
        "latency": "latency",
        "diff_age": "diff_age",
        "hor_speed": "hor_speed",
        "trk_gnd": "trk_gnd",
        "ver_speed": "ver_speed",
        "reserved": "reserved",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "nov_header_idle_time",
            "latency",
            "diff_age",
            "hor_speed",
            "trk_gnd",
            "ver_speed",
            "reserved",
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
            "sol_status_status",
            "vel_type_type",
        )
    )
