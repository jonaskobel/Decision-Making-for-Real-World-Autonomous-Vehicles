"""Recorded lane and intersection marker events; these are not an HD map."""

from ..types import BagMessage, ChannelUpdate
from .helpers import array, xyz, xyzw, stamp, number, update

PREFIX = "/planning/scenario_planning/lane_driving/behavior_planning/"
LANES = PREFIX + "behavior_path_planner/drivable_lanes/static_obstacle_avoidance"
INTERSECTION = PREFIX + "behavior_velocity_planner/debug/intersection"


def extract_marker(marker) -> dict:
    """Project one visualization marker including removal semantics.

    Args: marker is visualization_msgs/Marker.
    Returns: Geometry, identity, source time, appearance and lifetime.
    """

    return {
        "namespace": marker.ns,
        "id": int(marker.id),
        "type": int(marker.type),
        "action": int(marker.action),
        "frame_id": marker.header.frame_id,
        "source_ns": stamp(marker.header.stamp),
        "lifetime_ns": stamp(marker.lifetime),
        "position": array(xyz(marker.pose.position)),
        "orientation": array(xyzw(marker.pose.orientation)),
        "points": array([xyz(p) for p in marker.points], 3),
        "scale": array(xyz(marker.scale)),
        "text": marker.text,
        "color": (marker.color.r, marker.color.g, marker.color.b, marker.color.a),
        "frame_locked": bool(marker.frame_locked),
    }


class LaneExtractor:
    """Marker producer. Args: None. Persistent state is replayed by StateStore."""

    topics = (LANES, INTERSECTION)
    provides = ("lanes.markers", "traffic.intersection_markers")

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Extract marker events.

        Args: message contains MarkerArray.
        Returns: One event-channel update, retaining DELETE/DELETEALL.
        """

        channel = self.provides[0 if message.topic == LANES else 1]
        return (
            update(
                channel, message, tuple(extract_marker(m) for m in message.data.markers)
            ),
        )
