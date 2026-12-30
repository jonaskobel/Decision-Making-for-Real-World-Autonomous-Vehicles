"""Shared data contracts. Positions use metres, velocities m/s, times int64 ns."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import numpy as np


@dataclass(frozen=True)
class TimeFrame:
    """Optional half-open recording-time interval.

    Args:
        start_ns: Inclusive lower bound, or None for recording start.
        end_ns: Exclusive upper bound, or None for recording end.
    """

    start_ns: int | None = None
    end_ns: int | None = None

    def __post_init__(self) -> None:
        """Validate bounds. Returns: None. Raises: ValueError for reversed bounds."""
        for value in (self.start_ns, self.end_ns):
            if value is not None and type(value) is not int:
                raise ValueError("TimeFrame bounds must be integer nanoseconds or None")
        if self.start_ns is not None and self.end_ns is not None:
            if self.end_ns <= self.start_ns:
                raise ValueError("end_ns must be greater than start_ns")


@dataclass(frozen=True)
class SceneSource:
    """Recording source. Args: name identifies the scene; paths are MCAP files."""

    name: str
    paths: tuple[Path, ...]


@dataclass(frozen=True)
class BagMessage:
    """Decoded envelope.

    Args:
        topic: ROS topic.
        type_name: Recorded ROS message type.
        received_ns: MCAP log time; used for causal replay.
        sequence: Stable order in the merged selected stream.
        data: Decoded ROS message, not retained by the pipeline.
    """

    topic: str
    type_name: str
    received_ns: int
    sequence: int
    data: Any


@dataclass(frozen=True)
class ChannelUpdate:
    """One extracted sample.

    Args:
        channel: Stable public name, e.g. objects.tracked.
        received_ns: Time this information became available in the bag.
        source_ns: Measurement timestamp, or None if unavailable.
        frame_id: Coordinate frame, or empty for non-geometric data.
        data: Typed payload.
        topic: Originating ROS topic.
        persistent: True for calibration/static context.
    """

    channel: str
    received_ns: int
    source_ns: int | None
    frame_id: str
    data: Any
    topic: str = ""
    persistent: bool = False


@dataclass(frozen=True)
class EgoMotion:
    """Ego observation.

    Args:
        position: World XYZ (3,).
        orientation: Quaternion XYZW (4,).
        velocity: Linear velocity in child_frame (3,).
        angular_velocity: Angular velocity in child_frame (3,).
        child_frame: Twist reference frame.
        pose_covariance: Flattened 6x6 covariance.
        twist_covariance: Flattened 6x6 covariance.
    """

    position: np.ndarray
    orientation: np.ndarray
    velocity: np.ndarray
    angular_velocity: np.ndarray
    child_frame: str
    pose_covariance: np.ndarray
    twist_covariance: np.ndarray


@dataclass(frozen=True)
class Trajectory:
    """Trajectory arrays.

    Args:
        position: XYZ points (P, 3).
        orientation: XYZW quaternions (P, 4).
        time_ns: Relative times (P,); repeated zeros do not define timing.
        attributes: Additional per-point numeric arrays.
    """

    position: np.ndarray
    orientation: np.ndarray
    time_ns: np.ndarray
    attributes: Mapping[str, np.ndarray] = field(default_factory=dict)


@dataclass(frozen=True)
class ObjectBatch:
    """Objects from ONE message; no per-point Python objects.

    Args:
        ids: Full track UUID strings (N,).
        position, velocity, dimensions: Numeric arrays (N, 3). Velocity is
            expressed in object-local axes in PredictedObjects.
        orientation: XYZW quaternions (N, 4).
        labels: Highest-probability classification (N,).
        class_offsets: Bounds into classifications (N+1,).
        classifications: All label/probability pairs (C, 2).
        path_owner: Observation index of each predicted path (K,).
        path_offsets: Bounds into predicted points (K+1,).
        path_step_ns, path_confidence: Per-path arrays (K,).
        path_position, path_orientation: All predicted poses.
        footprint_offsets, footprint: Shape polygons in object-local axes.
        attributes: Covariances, flags, shape types and other retained fields.
    """

    ids: np.ndarray
    position: np.ndarray
    orientation: np.ndarray
    velocity: np.ndarray
    dimensions: np.ndarray
    labels: np.ndarray
    class_offsets: np.ndarray
    classifications: np.ndarray
    path_owner: np.ndarray
    path_offsets: np.ndarray
    path_step_ns: np.ndarray
    path_confidence: np.ndarray
    path_position: np.ndarray
    path_orientation: np.ndarray
    footprint_offsets: np.ndarray
    footprint: np.ndarray
    attributes: Mapping[str, np.ndarray] = field(default_factory=dict)


@dataclass(frozen=True)
class SceneState:
    """Causal snapshot.

    Args:
        timestamp_ns: Replay cutoff.
        channels: Latest already received update per channel.
    """

    timestamp_ns: int
    channels: Mapping[str, ChannelUpdate]

    def get(self, name: str, max_age_s: float | None = None) -> ChannelUpdate | None:
        """Select a valid channel.

        Args:
            name: Registered channel name.
            max_age_s: Maximum source AND recording age for dynamic data.
        Returns:
            Update or None for missing, future-dated or stale data.
        """
        update = self.channels.get(name)
        if update is None or update.received_ns > self.timestamp_ns:
            return None
        if update.persistent:
            return update
        if update.source_ns is not None and update.source_ns > self.timestamp_ns:
            return None
        if max_age_s is None:
            return update
        oldest = update.received_ns
        if update.source_ns is not None:
            oldest = min(oldest, update.source_ns)
        if self.timestamp_ns - oldest > int(max_age_s * 1e9):
            return None
        return update


@dataclass(frozen=True)
class RelativeGeometry:
    """Aligned object features.

    Args:
        ids: Track IDs.
        position: Object centres in ego coordinates (N, 3).
        speed: Ground-speed magnitudes (N,).
        distance: XY centre distances (N,).
        yaw: Object yaw relative to ego (N,).
        dimensions: Object extent (N, 3).
        valid: Whether geometry and motion are evaluable (N,).
        corridor_overlap: Rectangle/reference-corridor intersection (N,).
        corridor_source: planned_trajectory or straight_heading_fallback.
        corridor: XY reference polyline in ego coordinates.
        objects: Original batch; indices remain aligned.
    """

    ids: np.ndarray
    position: np.ndarray
    speed: np.ndarray
    distance: np.ndarray
    yaw: np.ndarray
    dimensions: np.ndarray
    valid: np.ndarray
    corridor_overlap: np.ndarray
    corridor_source: str
    corridor: np.ndarray
    objects: ObjectBatch


@dataclass(frozen=True)
class EvaluationContext:
    """Shared trigger input.

    Args:
        state: Causal channel snapshot.
        history: MotionHistory service.
        geometry: Prepared relative features or None if unavailable.
    """

    state: SceneState
    history: Any
    geometry: RelativeGeometry | None


@dataclass(frozen=True)
class TriggerResult:
    """Trigger evidence.

    Args:
        name: Trigger/group identifier.
        status: true, false or unknown.
        anchors: Track IDs binding this condition to an episode.
        evidence: JSON-compatible measurements and reasons.
    """

    name: str
    status: str
    anchors: tuple[str, ...] = ()
    evidence: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EpisodeEvent:
    """Episode transition.

    Args:
        kind: started, cancelled, confirmed, incomplete or rearmed.
        key: Stable group/anchor key.
        start_ns: First matching replay time.
        timestamp_ns: Transition time.
        result: Latest trigger evidence.
    """

    kind: str
    key: str
    start_ns: int
    timestamp_ns: int
    result: TriggerResult


@dataclass(frozen=True)
class SceneWindow:
    """Causal observation window at a decision time.

    Args:
        start_ns, end_ns: Inclusive observation and decision times.
        updates: Extracted history, including initial context.
        final_state: State at the decision time.
        event: Confirmation evidence, or None for explicit timestamp sampling.
    """

    start_ns: int
    end_ns: int
    updates: tuple[ChannelUpdate, ...]
    final_state: SceneState
    event: EpisodeEvent | None = None


@dataclass(frozen=True)
class AnalysisResult:
    """Analysis output shared by JSON and plots.

    Args:
        context: Decision-time state and geometry.
        relevant, uncertain: Per-object boolean masks.
        reasons: Per-object reason tuples.
        predicted_conflict: Per-object True or None; no unsupported clearance.
        traffic: Traffic observations and planner evidence.
        map_context: Optional provider results.
        zone: XY influence polygon in ego coordinates.
        selection: Optional experimental object-budget metadata; empty for legacy.
    """

    context: EvaluationContext
    relevant: np.ndarray
    uncertain: np.ndarray
    reasons: tuple[tuple[str, ...], ...]
    predicted_conflict: tuple[bool | None, ...]
    traffic: Mapping[str, Any]
    map_context: Mapping[str, Any]
    zone: np.ndarray
    selection: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SampleData:
    """Decision-time facts passed to every prompt template.

    Args:
        scene: Validated scene dictionary containing only relevant objects.
        camera: Image timing and availability, without image bytes.
        quality: Selection policy and missing/uncertain information.
        extensions: Optional richer observations for future experiments. Existing
            prompts use the legacy projection unless explicitly opted in.

    Nested mappings are read-only by contract; builders copy them from live state.
    Ground truth and model answers never belong here. Extensions may contain
    additional observations, but never change the selected legacy scene.
    """

    scene: Mapping[str, Any]
    camera: Mapping[str, Any]
    quality: Mapping[str, Any]
    extensions: Mapping[str, Any] = field(default_factory=dict)

    @property
    def objects(self) -> tuple[Mapping[str, Any], ...]:
        """Access selected objects. Args: None. Returns: Ordered object records."""
        return tuple(self.scene["objects"])

    @property
    def object_ids(self) -> tuple[str, ...]:
        """Access stable sample-local IDs. Args: None. Returns: Ordered ID tuple."""
        return tuple(obj["id"] for obj in self.objects)

    def to_dict(self, *, include_extensions: bool = True) -> dict:
        """Copy facts; include_extensions=False reproduces the legacy payload."""
        from copy import deepcopy

        result = {
            "schema_version": "1.0",
            "scene": dict(self.scene),
            "camera": dict(self.camera),
            "quality": dict(self.quality),
        }
        if include_extensions and self.extensions:
            result["extensions"] = dict(self.extensions)
        return deepcopy(result)


@dataclass(frozen=True)
class LLMSample:
    """Exportable multimodal sample.

    Args:
        sample_id: Deterministic source/time/config identifier.
        summary: LLM scene description.
        manifest: Provenance and quality information.
        image_jpeg: Selected JPEG bytes, or None.
        plots: Plotly figures keyed by all/relevant.
        data: Frozen-in-time prompt facts; optional for older Python callers.
        images_jpeg: Optional additional camera views; front remains image_jpeg.
    """

    sample_id: str
    summary: Mapping[str, Any]
    manifest: Mapping[str, Any]
    image_jpeg: bytes | None
    plots: Mapping[str, Any]
    data: SampleData | None = None
    images_jpeg: Mapping[str, bytes] = field(default_factory=dict)
