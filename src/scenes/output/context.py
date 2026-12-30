"""Build additive experimental context while keeping the legacy scene unchanged."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..analysis.geometry import rotation, transform_points
from ..config import PipelineConfig
from ..state.sampling import build_context, to_ego_matrix
from ..types import AnalysisResult, SceneState, SceneWindow
from .context_objects import (
    historical_objects,
    numeric_vector,
    observed_objects,
    pose_record,
)
from .summary import finite

CONTEXT_CHANNELS = ("ego.motion", "ego.gear", "ego.trajectory", "objects.tracked")


def source_status(state: SceneState, channel: str, max_age_s: float) -> dict:
    """Explain source availability without replacing missing information by facts.

    Args: state defines causal cutoff; channel names an observation; max_age_s is
        the existing freshness bound for source and receipt time.
    Returns: JSON metadata; available does not guarantee every numeric field valid.
    """
    item = state.channels.get(channel)
    result = {
        "status": "unavailable",
        "reason": "missing",
        "topic": None,
        "frame_id": None,
        "source_time_ns": None,
        "received_time_ns": None,
        "source_age_s": None,
        "received_age_s": None,
    }
    if item is None:
        return result
    result.update(
        {
            "topic": item.topic,
            "frame_id": item.frame_id,
            "source_time_ns": None if item.source_ns is None else str(item.source_ns),
            "received_time_ns": str(item.received_ns),
            "source_age_s": (
                None
                if item.source_ns is None
                else (state.timestamp_ns - item.source_ns) / 1e9
            ),
            "received_age_s": (state.timestamp_ns - item.received_ns) / 1e9,
        }
    )
    if item.received_ns > state.timestamp_ns:
        result["reason"] = "future_received"
    elif item.source_ns is None:
        result["reason"] = "missing_source_time"
    elif item.source_ns > state.timestamp_ns:
        result["reason"] = "future_source"
    elif state.get(channel, max_age_s) is None:
        result["reason"] = "stale"
    else:
        result.update(status="available", reason=None)
    return result


def source_records(state: SceneState, config: PipelineConfig) -> dict:
    """Describe context sources. Args: state/config define cutoff. Returns: mapping."""
    records = {
        name: source_status(state, name, config.max_age_s) for name in CONTEXT_CHANNELS
    }
    item = state.get("objects.tracked", config.max_age_s)
    if item is not None and records["objects.tracked"]["status"] == "available":
        records["objects.tracked"]["object_count"] = len(item.data.ids)
        records["objects.tracked"]["observation_state"] = (
            "empty" if not len(item.data.ids) else "nonempty"
        )
    return records


def yaw_value(orientation) -> float | None:
    """Read orientation yaw. Args: orientation is XYZW. Returns: radians or null."""
    try:
        matrix = rotation(orientation)
    except ValueError:
        return None
    return finite(np.arctan2(matrix[1, 0], matrix[0, 0]))


def motion_state(speed, forward, threshold: float) -> str | None:
    """Classify observed motion. Args: m/s values and threshold. Returns: state/null."""
    if speed is None:
        return None
    if speed <= threshold:
        return "stopped"
    if forward is None:
        return "moving"
    if forward > threshold:
        return "moving_forward"
    if forward < -threshold:
        return "reversing"
    return "moving"


def ego_record(state: SceneState, config: PipelineConfig, history=None) -> dict:
    """Copy ego motion in declared frames and optionally its observed wait duration.

    Args: state/config define validity; history is only the current duration service.
    Returns: Recorded pose, signed forward speed when child frame is base_link,
        motion state and source metadata. Unknown frames are not guessed.
    """
    source = source_status(state, "ego.motion", config.max_age_s)
    item = state.get("ego.motion", config.max_age_s)
    threshold = config.stopped.max_stationary_speed_mps
    result = {
        "status": source["status"],
        "source": source,
        "pose": None,
        "speed_mps": None,
        "longitudinal_velocity_mps": None,
        "motion_state": None,
        "velocity_frame_id": None,
        "linear_velocity_mps": None,
        "angular_velocity_rps": None,
        "yaw_rad": None,
        "gear": None,
        "stationary_for_s": None,
        "pose_valid": False,
        "stationary_duration_is_lower_bound": True,
        "stationary_speed_threshold_mps": threshold,
    }
    if item is None or source["status"] != "available":
        return result
    motion = item.data
    speed = finite(np.linalg.norm(motion.velocity[:2]))
    forward = finite(motion.velocity[0]) if motion.child_frame == "base_link" else None
    gear = state.get("ego.gear", config.max_age_s)
    result.update(
        {
            "pose": pose_record(motion.position, motion.orientation, item.frame_id),
            "speed_mps": speed,
            "longitudinal_velocity_mps": forward,
            "motion_state": motion_state(speed, forward, threshold),
            "velocity_frame_id": motion.child_frame,
            "linear_velocity_mps": numeric_vector(motion.velocity),
            "angular_velocity_rps": numeric_vector(motion.angular_velocity),
            "yaw_rad": yaw_value(motion.orientation),
            "pose_valid": bool(np.isfinite(motion.position).all())
            and (yaw_value(motion.orientation) is not None),
            "gear": None if gear is None else gear.data.get("name"),
            "stationary_for_s": (
                None
                if history is None
                else finite(
                    history.motion_duration("__ego__", state.timestamp_ns, threshold)
                )
            ),
        }
    )
    return result


def planning_record(state: SceneState, config: PipelineConfig) -> dict:
    """Describe current planner intent at the nearest suitable trajectory point.

    Args: state/config provide ego, trajectory, freshness and maximum XY distance.
    Returns: Planned speed and centre-to-point distance, never a control command.
    """
    source = source_status(state, "ego.trajectory", config.max_age_s)
    result = {
        "status": "unavailable",
        "reason": source["reason"],
        "source": source,
        "nearest_point_index": None,
        "nearest_point_distance_m": None,
        "planned_speed_mps": None,
        "max_point_distance_m": config.sample_context.planning_point_max_distance_m,
        "interpretation": "existing_planner_intent_not_required_action",
    }
    item = state.get("ego.trajectory", config.max_age_s)
    if item is None or source["status"] != "available":
        return result
    speeds = item.data.attributes.get("longitudinal_velocity_mps")
    if speeds is None:
        result["reason"] = "missing_planned_speed"
        return result
    matrix = to_ego_matrix(state, item.frame_id, item.source_ns, config.max_age_s)
    if matrix is None:
        result["reason"] = "ego_transform_unavailable"
        return result
    points = transform_points(item.data.position, matrix)
    valid = np.isfinite(points).all(axis=1) & np.isfinite(speeds)
    rows = np.flatnonzero(valid)
    if not len(rows):
        result["reason"] = "no_valid_trajectory_points"
        return result
    distances = np.linalg.norm(points[rows, :2], axis=1)
    nearest = int(np.argmin(distances))
    row, distance = int(rows[nearest]), float(distances[nearest])
    result.update(nearest_point_index=row, nearest_point_distance_m=distance)
    if distance > result["max_point_distance_m"]:
        result["reason"] = "nearest_point_too_far"
        return result
    result.update(status="available", reason=None, planned_speed_mps=float(speeds[row]))
    return result


class SampleContextBuilder:
    """Additive output service. Args: config preserves existing timing/selection."""

    def __init__(self, config: PipelineConfig):
        """Store configuration. Args: config is PipelineConfig. Returns: None."""
        self.config = config

    def build(
        self,
        window: SceneWindow,
        analysis: AnalysisResult,
        snapshots: tuple[SceneState, ...],
        mapping: dict[str, str],
    ) -> dict:
        """Build rich current facts and compact preceding observations.

        Args: window/analysis share the current cutoff; snapshots are recording-local
            causal states; mapping retains legacy short IDs, without renumbering.
        Returns: JSON-safe extension data. No legacy scene or live state is modified.
        """
        config = self.config
        state = window.final_state
        reverse = {track: identity for identity, track in mapping.items()}
        history = self._history(window.end_ns, snapshots, reverse)
        return {
            "schema_version": "1.0",
            "decision_time_ns": str(window.end_ns),
            "object_selection_policy": "all_fresh_observations_not_prompt_selection",
            "relative_position_reference": "ego_pose_of_each_snapshot",
            "velocity_definition": "ground_velocity_not_relative_closing_speed",
            "ego": ego_record(state, config, analysis.context.history),
            "planning_context": planning_record(state, config),
            "objects": observed_objects(
                state, config, reverse, analysis.context.geometry, analysis
            ),
            "sources": source_records(state, config),
            "history": {
                "max_age_s": config.history_s,
                "interval_s": config.sample_context.history_interval_s,
                "max_snapshots": config.sample_context.history_max_snapshots,
                "order": "oldest_to_newest",
                "relative_position_reference": "ego_pose_of_each_snapshot",
                "snapshots": history,
            },
        }

    def _history(
        self, timestamp_ns: int, snapshots: tuple[SceneState, ...], mapping: dict
    ) -> list:
        """Copy eligible historical states. Args: cutoff/states/IDs. Returns: records."""
        maximum_age = int(self.config.history_s * 1e9)
        eligible = {
            state.timestamp_ns: state
            for state in snapshots
            if 0 < timestamp_ns - state.timestamp_ns <= maximum_age
        }
        states = sorted(eligible.values(), key=lambda item: item.timestamp_ns)
        states = states[-self.config.sample_context.history_max_snapshots :]
        result = []
        for state in states:
            context = build_context(state, None, self.config)
            result.append(
                {
                    "timestamp_ns": str(state.timestamp_ns),
                    "age_s": (timestamp_ns - state.timestamp_ns) / 1e9,
                    "ego": ego_record(state, self.config),
                    "objects": historical_objects(
                        state, self.config, mapping, context.geometry
                    ),
                    "sources": source_records(state, self.config),
                }
            )
        return result


def validate_extensions(extensions: dict) -> None:
    """Validate optional experimental facts independently of the legacy scene.

    Args: extensions is the additive context mapping; an empty mapping is legacy.
    Returns: None. Raises: ValueError for invalid types, nonfinite JSON or schema.
    """
    if not isinstance(extensions, dict):
        raise ValueError("Sample extensions must be a mapping")
    if not extensions:
        return
    try:
        canonical = json.loads(json.dumps(extensions, allow_nan=False))
    except (ValueError, TypeError) as error:
        raise ValueError("Sample extensions must contain finite JSON data") from error
    errors = sorted(
        extension_validator().iter_errors(canonical), key=lambda e: str(e.path)
    )
    if errors:
        error = errors[0]
        path = ".".join(map(str, error.absolute_path)) or "extensions"
        raise ValueError(f"{path}: {error.message}")


@lru_cache(maxsize=1)
def extension_validator():
    """Compile the extension schema once. Args: None. Returns: JSON validator."""
    from jsonschema import Draft202012Validator

    path = Path(__file__).with_name("sample_extensions.schema.json")
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)
