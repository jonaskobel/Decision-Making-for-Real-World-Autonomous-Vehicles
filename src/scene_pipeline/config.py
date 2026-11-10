"""Explicit, serializable hyperparameters; no runtime plugin discovery."""

from dataclasses import dataclass, field

from utils.validation import positive

from .types import TimeFrame
from .followup import FollowupConfig


@dataclass(frozen=True)
class ManualTimestampConfig:
    """Manual trigger timing.

    Args: timestamp_ns is the exact decision time; observation_duration_s sets
        the preceding history window, independently of vehicle conditions.
    """

    timestamp_ns: int
    observation_duration_s: float

    def __post_init__(self) -> None:
        """Validate exact cutoff and finite duration. Returns: None or raises ValueError."""
        if type(self.timestamp_ns) is not int:
            raise ValueError("manual_timestamp_ns must be integer nanoseconds")
        positive("observation_duration_s", self.observation_duration_s)
        if int(self.observation_duration_s * 1e9) < 1:
            raise ValueError("observation_duration_s must be at least one nanosecond")

    @property
    def start_ns(self) -> int:
        """Return the beginning of the requested observation window, in ns."""
        return self.timestamp_ns - int(self.observation_duration_s * 1e9)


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
    """

    opening_angle_deg: float = 100.0
    radius_m: float = 60.0
    corridor_half_width_m: float = 1.5
    horizon_s: float = 5.0
    ego_length_m: float = 4.8
    ego_width_m: float = 2.0
    maneuver_context_radius_m: float = 30.0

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
        manual_timestamp_ns: Export once at this time instead of automatic rules.
        stopped, queue, analysis: Explicit module hyperparameters.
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
    manual_timestamp_ns: int | None = None
    followup: FollowupConfig = field(default_factory=FollowupConfig)
    stopped: StoppedVehicleConfig = field(default_factory=StoppedVehicleConfig)
    queue: QueueConfig = field(default_factory=QueueConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)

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
        timestamp = self.manual_timestamp_ns
        if timestamp is not None:
            ManualTimestampConfig(timestamp, self.observation_duration_s)
            bounds = self.timeframe
            if bounds.start_ns is not None and timestamp < bounds.start_ns:
                raise ValueError("Manual timestamp is before timeframe.start_ns")
            if bounds.end_ns is not None and timestamp >= bounds.end_ns:
                raise ValueError("Manual timestamp must be before timeframe.end_ns")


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
        ("followup", FollowupConfig),
    ):
        if name in values:
            values[name] = constructor(**values[name])
    if "timeframe" in values:
        bounds = values["timeframe"] or {}
        values["timeframe"] = TimeFrame(
            **{key: parse_time(value) for key, value in bounds.items()}
        )
    return PipelineConfig(**values)
