"""Features from /perception/occupancy_grid_map/map.

Message schema: nav_msgs/msg/OccupancyGrid, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._sensor_features import extract_occupancy_grid
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class PerceptionOccupancyGridMapMapFeatures(TopicFeatures):
    """Sample-aligned features for /perception/occupancy_grid_map/map."""


class PerceptionOccupancyGridMapMap(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/perception/occupancy_grid_map/map"
    MESSAGE_TYPE = "nav_msgs/msg/OccupancyGrid"
    RESULT_TYPE = PerceptionOccupancyGridMapMapFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "width",
            "height",
            "resolution",
            "cell_count",
            "data_cell_count",
            "unknown_count",
            "unknown_fraction",
            "known_count",
            "invalid_count",
            "known_min",
            "known_max",
            "known_mean",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "origin",
            "map_load_time_ns",
            "data_size_consistent",
        )
    )

    def _extract_row(self, message):
        return extract_occupancy_grid(message)
