"""Ego motion, gear and planned trajectory projections."""

from ..types import BagMessage, ChannelUpdate, EgoMotion, Trajectory
from .helpers import array, xyz, xyzw, stamp, number, update

MOTION = "/localization/kinematic_state"
GEAR = "/vehicle/status/gear_status"
TRAJECTORY = "/planning/scenario_planning/trajectory"

GEARS = {0: "NONE", 1: "NEUTRAL", 2: "DRIVE", 20: "REVERSE", 22: "PARK", 23: "LOW"}

GEARS.update({code: f"DRIVE_{code-1}" for code in range(3, 20)})
GEARS.update({21: "REVERSE_2", 24: "LOW_2"})


def extract_motion(message) -> EgoMotion:
    """Project Odometry.

    Args: message is nav_msgs/Odometry.
    Returns: Complete pose/twist and covariances in their declared frames.
    """
    pose, twist = message.pose.pose, message.twist.twist

    return EgoMotion(
        array(xyz(pose.position)),
        array(xyzw(pose.orientation)),
        array(xyz(twist.linear)),
        array(xyz(twist.angular)),
        message.child_frame_id,
        array(message.pose.covariance),
        array(message.twist.covariance),
    )


def extract_trajectory(message) -> Trajectory:
    """Project planned points.

    Args: message is autoware Trajectory.
    Returns: All points, timing and motion fields without resampling.
    """
    points = message.points
    names = (
        "longitudinal_velocity_mps",
        "lateral_velocity_mps",
        "acceleration_mps2",
        "heading_rate_rps",
        "front_wheel_angle_rad",
        "rear_wheel_angle_rad",
    )
    attributes = {name: array([getattr(p, name) for p in points]) for name in names}

    return Trajectory(
        array([xyz(p.pose.position) for p in points], 3),
        array([xyzw(p.pose.orientation) for p in points], 4),
        array([stamp(p.time_from_start) for p in points], dtype="int64"),
        attributes,
    )


class EgoExtractor:
    """Ego channel producer. Args: None. Attributes: topics/provides declare wiring."""

    topics = (MOTION, GEAR, TRAJECTORY)
    provides = ("ego.motion", "ego.gear", "ego.trajectory")

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Project one ego message.

        Args: message belongs to one of topics.
        Returns: A single channel update.
        """
        if message.topic == MOTION:
            return (update("ego.motion", message, extract_motion(message.data)),)

        if message.topic == TRAJECTORY:
            return (
                update("ego.trajectory", message, extract_trajectory(message.data)),
            )

        code = number(message.data.report)
        name = GEARS.get(code, f"GEAR_{code}")
        return (update("ego.gear", message, {"name": name, "code": code}),)
