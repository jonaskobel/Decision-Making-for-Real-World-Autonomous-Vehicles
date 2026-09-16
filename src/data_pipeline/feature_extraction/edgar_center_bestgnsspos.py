"""Features from /edgar/sensor/gnss/novatel/center/bestgnsspos.

Message schema: novatel_oem7_msgs/msg/BESTGNSSPOS, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarCenterBestgnssposFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/sensor/gnss/novatel/center/bestgnsspos."""


class EdgarCenterBestgnsspos(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/edgar/sensor/gnss/novatel/center/bestgnsspos"
    MESSAGE_TYPE = "novatel_oem7_msgs/msg/BESTGNSSPOS"
    RESULT_TYPE = EdgarCenterBestgnssposFeatures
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
        "pos_type_type": "pos_type.type",
        "lat": "lat",
        "lon": "lon",
        "hgt": "hgt",
        "undulation": "undulation",
        "datum_id": "datum_id",
        "lat_stdev": "lat_stdev",
        "lon_stdev": "lon_stdev",
        "hgt_stdev": "hgt_stdev",
        "stn_id": "stn_id",
        "diff_age": "diff_age",
        "sol_age": "sol_age",
        "num_svs": "num_svs",
        "num_sol_svs": "num_sol_svs",
        "num_sol_l1_svs": "num_sol_l1_svs",
        "num_sol_multi_svs": "num_sol_multi_svs",
        "reserved": "reserved",
        "ext_sol_stat_status": "ext_sol_stat.status",
        "galileo_beidou_sig_mask": "galileo_beidou_sig_mask",
        "gps_glonass_sig_mask": "gps_glonass_sig_mask",
    }
    NUMERIC_FIELDS = frozenset(
        (
            "nov_header_idle_time",
            "lat",
            "lon",
            "hgt",
            "undulation",
            "lat_stdev",
            "lon_stdev",
            "hgt_stdev",
            "diff_age",
            "sol_age",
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
            "pos_type_type",
            "datum_id",
            "stn_id",
            "num_svs",
            "num_sol_svs",
            "num_sol_l1_svs",
            "num_sol_multi_svs",
            "reserved",
            "ext_sol_stat_status",
            "galileo_beidou_sig_mask",
            "gps_glonass_sig_mask",
        )
    )
