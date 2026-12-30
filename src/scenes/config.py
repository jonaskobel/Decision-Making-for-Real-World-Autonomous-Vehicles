"""Explicit, serializable hyperparameters; no runtime plugin discovery."""

from dataclasses import dataclass, field
from collections.abc import Mapping

from utils.validation import positive

from .types import TimeFrame


@dataclass(frozen=True)
class StoppedVehicleConfig:
    """Standing-vehicle sensitivity.

    Args: angle is FULL degrees; distances metres; durations seconds; speed m/s.
        min_vehicle_count counts stationary qualifying vehicles in the sector.
    """

    opening_angle_deg: float = 30.0
    radius_m: float = 40.0
    min_distance_m: float = 1.0
    max_stationary_speed_mps: float = 0.3
    min_stationary_duration_s: float = 1.0
    min_vehicle_count: int = 1
    require_corridor_overlap: bool = True

    def __post_init__(self) -> None:
        """Validate configuration. Returns: None; invalid values raise ValueError."""
        for name in ("opening_angle_deg", "radius_m"):
            positive(name, getattr(self, name))
        for name in (
            "min_distance_m",
            "max_stationary_speed_mps",
            "min_stationary_duration_s",
        ):
            positive(name, getattr(self, name), allow_zero=True)
        if self.opening_angle_deg > 360 or self.min_distance_m >= self.radius_m:
            raise ValueError("Invalid sector bounds")
        if type(self.min_vehicle_count) is not int or self.min_vehicle_count < 1:
            raise ValueError("min_vehicle_count must be a positive integer")


@dataclass(frozen=True)
class QueueConfig:
    """Queue sensitivity.

    Args: enabled adds an AND condition; following vehicles lie between ego and
        the anchor. Distances are metres and max_speed_mps is ground speed.
    """

    enabled: bool = False
    min_following_vehicle_count: int = 2
    max_longitudinal_gap_m: float = 15.0
    lateral_tolerance_m: float = 1.5
    max_speed_mps: float = 0.5

    def __post_init__(self) -> None:
        """Validate configuration. Returns: None; invalid values raise ValueError."""
        if (
            type(self.min_following_vehicle_count) is not int
            or self.min_following_vehicle_count < 1
        ):
            raise ValueError("Queue count must be a positive integer")
        for name in ("max_longitudinal_gap_m", "lateral_tolerance_m"):
            positive(name, getattr(self, name))
        positive("max_speed_mps", self.max_speed_mps, True)


@dataclass(frozen=True)
class AnalysisConfig:
    """Analysis geometry.

    Args: sector uses degrees/metres; corridor_half_width_m includes a margin;
        horizon_s limits prediction inspection. All are explicit assumptions.
        selection_policy opts into a bounded experimental selection; the legacy
        policy ignores max_selected_objects and context_object_quota.
    """

    opening_angle_deg: float = 100.0
    radius_m: float = 60.0
    corridor_half_width_m: float = 1.5
    horizon_s: float = 5.0
    ego_length_m: float = 4.8
    ego_width_m: float = 2.0
    maneuver_context_radius_m: float = 30.0
    selection_policy: str = "legacy"
    max_selected_objects: int = 12
    context_object_quota: int = 4

    def __post_init__(self) -> None:
        """Validate geometry. Returns: None; invalid values raise ValueError."""
        for name in (
            "opening_angle_deg",
            "radius_m",
            "corridor_half_width_m",
            "horizon_s",
            "ego_length_m",
            "ego_width_m",
            "maneuver_context_radius_m",
        ):
            positive(name, getattr(self, name))
        if self.opening_angle_deg > 360:
            raise ValueError("opening_angle_deg must be <= 360")
        if self.selection_policy not in ("legacy", "balanced"):
            raise ValueError("selection_policy must be legacy or balanced")
        if type(self.max_selected_objects) is not int or self.max_selected_objects < 1:
            raise ValueError("max_selected_objects must be a positive integer")
        valid_quota = (
            type(self.context_object_quota) is int
            and 0 <= self.context_object_quota <= self.max_selected_objects
        )
        if not valid_quota:
            raise ValueError("context_object_quota must be within the object budget")


@dataclass(frozen=True)
class SampleContextConfig:
    """Additive export settings, independent of trigger and sample timing.

    Args: history_interval_s spaces retained snapshots; history_max_snapshots
        bounds their count; planning_point_max_distance_m bounds planner lookup.
    """

    history_interval_s: float = 2.0
    history_max_snapshots: int = 30
    planning_point_max_distance_m: float = 5.0

    def __post_init__(self) -> None:
        """Reject invalid export limits. Returns: None."""
        positive("history_interval_s", self.history_interval_s)
        if int(self.history_interval_s * 1e9) < 1:
            raise ValueError("history_interval_s must be at least one nanosecond")
        positive("planning_point_max_distance_m", self.planning_point_max_distance_m)
        if type(self.history_max_snapshots) is not int or self.history_max_snapshots < 1:
            raise ValueError("history_max_snapshots must be a positive integer")


def default_side_camera_topics() -> dict[str, str]:
    """Return independent optional side-view topic settings. Args: None."""
    names = {
        "front_left": "frontleft", "front_right": "frontright",
        "rear_left": "rearleft", "rear_right": "rearright",
    }
    return {
        view: f"/edgar/sensor/camera/basler/{name}/image_resized_compressed"
        for view, name in names.items()
    }


@dataclass(frozen=True)
class PipelineConfig:
    """Top-level pipeline settings.

    Args:
        timeframe: Optional half-open recording interval.
        observation_duration_s: Required continuous trigger duration.
        max_age_s: Maximum age for dynamic geometry.
        history_s: Retained motion history, including pre-trigger observations.
        rearm_duration_s: Continuous FALSE time before another episode.
        tick_s: Maximum interval between trigger/timer evaluations.
        camera_topic: CompressedImage topic used for the sample.
        camera_max_age_s: Maximum source and receipt age for the image.
        require_camera: Skip multimodal export when no valid image exists.
        stopped, queue, analysis: Explicit module hyperparameters.
        sample_context: Additional saved context, not an active prompt policy.
        side_camera_topics: Optional named compressed views; empty disables them.
    """

    timeframe: TimeFrame = field(default_factory=TimeFrame)
    observation_duration_s: float = 5.0
    max_age_s: float = 0.5
    history_s: float = 60.0
    rearm_duration_s: float = 1.0
    tick_s: float = 0.1
    camera_topic: str = (
        "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed"
    )
    camera_info_topic: str = "/edgar/sensor/camera/basler/frontcenter/camera_info"
    camera_max_age_s: float = 0.5
    require_camera: bool = True
    stopped: StoppedVehicleConfig = field(default_factory=StoppedVehicleConfig)
    queue: QueueConfig = field(default_factory=QueueConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    sample_context: SampleContextConfig = field(default_factory=SampleContextConfig)
    side_camera_topics: Mapping[str, str] = field(default_factory=default_side_camera_topics)

    def __post_init__(self) -> None:
        """Validate time limits. Returns: None; invalid values raise ValueError."""
        for name in (
            "observation_duration_s",
            "max_age_s",
            "history_s",
            "rearm_duration_s",
            "tick_s",
            "camera_max_age_s",
        ):
            positive(name, getattr(self, name))
            if int(getattr(self, name) * 1e9) < 1:
                raise ValueError(f"{name} must be at least one nanosecond")
        if self.history_s < self.stopped.min_stationary_duration_s:
            raise ValueError("history_s must cover min_stationary_duration_s")
        self._validate_side_cameras()

    def _validate_side_cameras(self) -> None:
        """Validate optional view wiring without changing front-camera rules."""
        if not isinstance(self.side_camera_topics, Mapping):
            raise ValueError("side_camera_topics must be a view-to-topic mapping")
        roles = set(default_side_camera_topics())
        if set(self.side_camera_topics) - roles:
            raise ValueError("Unknown side camera view")
        topics = list(self.side_camera_topics.values())
        if any(not isinstance(t, str) or not t.startswith("/") for t in topics):
            raise ValueError("Side camera topics must be absolute ROS topic names")
        if len(set(topics)) != len(topics) or self.camera_topic in topics:
            raise ValueError("Camera topics must be distinct")


def load_config(path) -> PipelineConfig:
    """Read explicit settings from YAML.

    Args: path names a YAML mapping with optional stopped/queue/analysis/timeframe sections.
    Returns: Validated PipelineConfig; unknown keys raise TypeError rather than being ignored.
    """
    from pathlib import Path
    import yaml
    from .io.scene_loader import parse_time

    values = yaml.safe_load(Path(path).read_text()) or {}
    if not isinstance(values, dict):
        raise ValueError("Configuration must be a YAML mapping")

    for name, constructor in (
        ("stopped", StoppedVehicleConfig),
        ("queue", QueueConfig),
        ("analysis", AnalysisConfig),
        ("sample_context", SampleContextConfig),
    ):
        if name in values:
            values[name] = constructor(**values[name])
    if "timeframe" in values:
        bounds = values["timeframe"] or {}
        values["timeframe"] = TimeFrame(
            **{key: parse_time(value) for key, value in bounds.items()}
        )
    return PipelineConfig(**values)
