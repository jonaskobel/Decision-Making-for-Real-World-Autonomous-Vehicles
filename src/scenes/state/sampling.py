"""Causal channel selection and coordinate normalization."""

from collections import deque

import numpy as np

from ..analysis.geometry import (
    rotation,
    transform_matrix,
    transform_points,
    corridor_overlap,
)
from ..config import PipelineConfig
from ..types import SceneState, EvaluationContext, RelativeGeometry


def lookup_transform(
    state: SceneState, source: str, target: str, source_ns: int, max_age_s: float
) -> np.ndarray | None:
    """Find target-from-source using already received TF edges.

    Args: state supplies TF; source/target identify frames; source_ns is the
        geometric measurement time; max_age_s bounds dynamic TF age.
    Returns: Homogeneous matrix, or None if a chain is unavailable.
        No future interpolation/extrapolation is performed.
    """
    if source == target and source:
        return np.eye(4)
    edges = select_transform_edges(state, source_ns, max_age_s)
    graph = {}
    for edge in edges:
        try:
            matrix = transform_matrix(edge["position"], edge["orientation"])
        except ValueError:
            continue
        graph.setdefault(edge["child"], []).append((edge["parent"], matrix))
        graph.setdefault(edge["parent"], []).append(
            (edge["child"], np.linalg.inv(matrix))
        )
    queue, visited = deque([(source, np.eye(4))]), {source}
    while queue:
        frame, result = queue.popleft()
        for neighbor, matrix in graph.get(frame, ()):
            if neighbor == target:
                return matrix @ result
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, matrix @ result))
    return None


def select_transform_edges(
    state: SceneState, source_ns: int, max_age_s: float
) -> tuple:
    """Select one transform per edge.

    Args: state is causal; source_ns is measurement time; max_age_s bounds age.
    Returns: Static edges and latest dynamic edges no later than source_ns.
    """
    selected = {}
    static = state.get("transforms.static")
    if static is not None:
        selected.update({(e["parent"], e["child"]): e for e in static.data})
    dynamic = state.get("transforms.dynamic")
    if dynamic is None:
        return tuple(selected.values())
    for edge in dynamic.data:
        if not 0 <= source_ns - edge["source_ns"] <= int(max_age_s * 1e9):
            continue
        if edge["received_ns"] > state.timestamp_ns:
            continue
        key = (edge["parent"], edge["child"])
        previous = selected.get(key)
        if previous is None or edge["source_ns"] >= previous["source_ns"]:
            selected[key] = edge
    return tuple(selected.values())


def to_ego_matrix(
    state: SceneState, frame_id: str, source_ns: int, max_age_s: float
) -> np.ndarray | None:
    """Build ego-reference-from-measurement transform.

    Args: state contains ego pose; frame_id/source_ns describe source geometry;
        max_age_s bounds ego and TF age.
    Returns: Matrix or None.
    """
    ego = state.get("ego.motion", max_age_s)
    if ego is None:
        return None
    world_from_source = lookup_transform(
        state, frame_id, ego.frame_id, source_ns, max_age_s
    )
    if world_from_source is None:
        return None
    try:
        world_from_ego = transform_matrix(ego.data.position, ego.data.orientation)
    except ValueError:
        return None
    return np.linalg.inv(world_from_ego) @ world_from_source


def reference_path(state: SceneState, config: PipelineConfig) -> tuple[np.ndarray, str]:
    """Select the currently known planned corridor.

    Args: state is causal; config supplies freshness and spatial limits.
    Returns: Ego-relative XY path and source label; straight fallback is explicit.
    """
    update = state.get("ego.trajectory", config.max_age_s)
    if update is not None and update.source_ns is not None:
        matrix = to_ego_matrix(
            state, update.frame_id, update.source_ns, config.max_age_s
        )
        if matrix is not None:
            points = transform_points(update.data.position, matrix)[:, :2]
            points = points[np.isfinite(points).all(axis=1)]
            if len(points) >= 2:
                first = int(np.argmin(np.linalg.norm(points, axis=1)))
                points = points[first:]
                if len(points) >= 2:
                    distance = np.r_[
                        0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))
                    ]
                    points = points[distance <= config.analysis.radius_m]
                    if len(points) >= 2:
                        return points, "planned_trajectory"
    return (
        np.array([[0.0, 0.0], [config.analysis.radius_m, 0.0]]),
        "straight_heading_fallback",
    )


def relative_yaws(quaternions: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Rotate object headings.

    Args: quaternions is (N,4); matrix maps source into ego coordinates.
    Returns: Ego-relative yaw (N,), NaN for invalid orientations.
    """
    result = np.full(len(quaternions), np.nan)
    for index, quaternion in enumerate(quaternions):
        try:
            heading = matrix[:3, :3] @ rotation(quaternion)[:, 0]
        except ValueError:
            continue
        result[index] = np.arctan2(heading[1], heading[0])
    return result


def effective_dimensions(batch) -> np.ndarray:
    """Build conservative rectangles for recorded shapes.

    Args: batch is ObjectBatch.
    Returns: Dimensions (N,3), enclosing nonempty local polygon footprints.
    """
    dimensions = batch.dimensions.copy()
    for index in range(len(batch.ids)):
        start, end = batch.footprint_offsets[index : index + 2]
        points = batch.footprint[start:end]
        if len(points):
            dimensions[index, :2] = 2 * np.max(np.abs(points[:, :2]), axis=0)
    return dimensions


def build_context(
    state: SceneState, history, config: PipelineConfig
) -> EvaluationContext:
    """Prepare shared trigger/analysis input.

    Args: state is a snapshot; history supplies track durations; config sets bounds.
    Returns: Context with aligned NumPy geometry, or geometry=None when unavailable.
    """
    objects = state.get("objects.tracked", config.max_age_s)
    if objects is None or objects.source_ns is None:
        return EvaluationContext(state, history, None)
    matrix = to_ego_matrix(state, objects.frame_id, objects.source_ns, config.max_age_s)
    if matrix is None:
        return EvaluationContext(state, history, None)
    batch = objects.data
    position = transform_points(batch.position, matrix)
    speed = np.linalg.norm(batch.velocity[:, :2], axis=1)
    yaws = relative_yaws(batch.orientation, matrix)
    dimensions = effective_dimensions(batch)
    valid = (
        np.isfinite(position).all(axis=1)
        & np.isfinite(yaws)
        & np.isfinite(speed)
        & np.isfinite(dimensions).all(axis=1)
        & (dimensions[:, :2] > 0).all(axis=1)
    )
    path, source = reference_path(state, config)
    overlap = corridor_overlap(
        position, yaws, dimensions, path, config.analysis.corridor_half_width_m
    )
    geometry = RelativeGeometry(
        batch.ids,
        position,
        speed,
        np.linalg.norm(position[:, :2], axis=1),
        yaws,
        dimensions,
        valid,
        overlap & valid,
        source,
        path,
        batch,
    )
    return EvaluationContext(state, history, geometry)
