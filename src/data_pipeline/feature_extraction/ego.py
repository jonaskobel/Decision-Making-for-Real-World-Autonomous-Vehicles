"""Numeric ego measurements from /localization/kinematic_state."""
from collections.abc import Mapping
from dataclasses import dataclass

from data_pipeline.numeric_stats import NumericSeries
from .extractor import TopicFeatureExtractor, TopicFeatures


FEATURES = {
    "longitudinal_velocity": "twist.twist.linear.x",
    "lateral_velocity": "twist.twist.linear.y",
    "heading_rate": "twist.twist.angular.z",
    "position_x": "pose.pose.position.x",
    "position_y": "pose.pose.position.y",
}


@dataclass(frozen=True, slots=True, eq=False)
class EgoFeatures(TopicFeatures):
    """Ego series, retaining the original named-attribute interface."""

    @property
    def longitudinal_velocity(self) -> NumericSeries | None:
        return self.numeric.get("longitudinal_velocity")

    @property
    def lateral_velocity(self) -> NumericSeries | None:
        return self.numeric.get("lateral_velocity")

    @property
    def heading_rate(self) -> NumericSeries | None:
        return self.numeric.get("heading_rate")

    @property
    def position_x(self) -> NumericSeries | None:
        return self.numeric.get("position_x")

    @property
    def position_y(self) -> NumericSeries | None:
        return self.numeric.get("position_y")


class Ego(TopicFeatureExtractor):
    """Collect one time window; preserve source frames and timestamps."""

    TOPIC = "/localization/kinematic_state"
    MESSAGE_TYPE = "nav_msgs/msg/Odometry"
    FEATURES = FEATURES
    RESULT_TYPE = EgoFeatures
    _SUPPORTED_FIELDS = frozenset(FEATURES)

    def __init__(self, attribs: Mapping[str, str] | None = None) -> None:
        selected = dict(FEATURES if attribs is None else attribs)
        unknown = set(selected) - self._SUPPORTED_FIELDS
        if unknown:
            raise ValueError(f"Unknown features: {sorted(unknown)}")
        self.NUMERIC_FIELDS = frozenset(selected)
        super().__init__(selected)
