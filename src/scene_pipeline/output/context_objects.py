"""Additional object facts for experiments, independent of legacy selection."""

import numpy as np

from ..analysis.geometry import transform_points
from ..extraction.objects import CLASS_NAMES
from ..state.sampling import to_ego_matrix
from .summary import finite


def numeric_vector(values) -> list:
    """Copy numeric values. Args: values is a vector. Returns: floats or nulls."""
    return [finite(value) for value in values]


def relative_position(values) -> dict:
    """Name ego axes. Args: values is XYZ or None. Returns: metre coordinates."""
    values = [None, None, None] if values is None else values
    return dict(zip(("forward", "left", "up"), (finite(v) for v in values)))


def pose_record(position, orientation, frame_id: str) -> dict:
    """Copy a recorded pose without relabelling its frame as map.

    Args: position/orientation are XYZ/XYZW; frame_id is the recorded parent frame.
    Returns: JSON-safe original-frame pose; invalid numbers remain null.
    """
    return {
        "frame_id": frame_id,
        "position_m": numeric_vector(position),
        "orientation_xyzw": numeric_vector(orientation),
    }


def class_name(label: int) -> str:
    """Name a class. Args: label is an upstream enum. Returns: name or UNKNOWN."""
    return CLASS_NAMES[label] if 0 <= label < len(CLASS_NAMES) else "UNKNOWN"


def attribute_value(batch, name: str, row: int):
    """Read an optional scalar. Args: batch/name/row select it. Returns: value/null."""
    values = batch.attributes.get(name)
    value = None if values is None else finite(values[row])
    if name == "existence_probability" and value is not None and not 0 <= value <= 1:
        return None
    return value


def classification_records(batch, row: int) -> list:
    """Copy classifications. Args: batch/row select an object. Returns: candidates."""
    start, end = batch.class_offsets[row : row + 2]
    result = []
    for label, probability in batch.classifications[start:end]:
        label = finite(label)
        label = None if label is None else int(label)
        probability = finite(probability)
        if probability is not None and not 0 <= probability <= 1:
            probability = None
        result.append(
            {
                "label": label,
                "class": "UNKNOWN" if label is None else class_name(label),
                "probability": probability,
            }
        )
    return result


def velocity_components(batch, geometry, row: int) -> tuple:
    """Rotate recorded object-local ground velocity into the ego heading axes.

    Args: batch is original observations; geometry carries relative yaw; row selects.
    Returns: signed forward/left m/s or nulls, never relative closing velocity.
    """
    if geometry is None:
        return None, None
    yaw = finite(geometry.yaw[row])
    velocity = batch.velocity[row, :2]
    if yaw is None or not np.isfinite(velocity).all():
        return None, None
    forward = velocity[0] * np.cos(yaw) - velocity[1] * np.sin(yaw)
    left = velocity[0] * np.sin(yaw) + velocity[1] * np.cos(yaw)
    return finite(forward), finite(left)


def compact_object(batch, row: int, geometry, item, mapping: dict) -> dict:
    """Describe one actual observation with stable identity and its own ego frame.

    Args: batch/row/item identify raw data; geometry may be unavailable; mapping is
        original track ID to the current sample's unchanged legacy short ID.
    Returns: Current or historical compact record, without inferred track matching.
    """
    track_id = str(batch.ids[row])
    label = int(batch.labels[row])
    position = None if geometry is None else geometry.position[row]
    forward, left = velocity_components(batch, geometry, row)
    valid = geometry is not None and bool(geometry.valid[row])
    return {
        "track_id": track_id,
        "legacy_object_id": mapping.get(track_id),
        "class": class_name(label),
        "pose": pose_record(batch.position[row], batch.orientation[row], item.frame_id),
        "relative_position_m": relative_position(position),
        "speed_mps": finite(np.linalg.norm(batch.velocity[row, :2])),
        "longitudinal_velocity_mps": forward,
        "lateral_velocity_mps": left,
        "geometry_valid": valid,
    }


def prediction_record(batch, row: int, item, matrix) -> dict | None:
    """Summarize the highest-confidence valid path without changing analysis.

    Args: batch/row select an object; item supplies source time/frame; matrix maps
        the recorded frame into this snapshot's ego frame, or is unavailable.
    Returns: Chosen path's confidence, full horizon and endpoint, or null. Ties use
        original path order. No future measured observations are read.
    """
    selected = None
    for index in np.flatnonzero(batch.path_owner == row):
        start, end = batch.path_offsets[index : index + 2]
        points = batch.path_position[start:end]
        confidence = finite(batch.path_confidence[index])
        step_ns = int(batch.path_step_ns[index])
        if confidence is None or not 0 < confidence <= 1 or step_ns <= 0:
            continue
        if not len(points) or not np.isfinite(points).all():
            continue
        if selected is None or confidence > selected[0]:
            selected = (confidence, step_ns, points)
    if selected is None:
        return None
    confidence, step_ns, points = selected
    endpoint = points[-1]
    relative = None if matrix is None else transform_points(points[-1:], matrix)[0]
    return {
        "selection_policy": "highest_valid_confidence_first_tie",
        "confidence": confidence,
        "time_step_s": step_ns / 1e9,
        "point_count": len(points),
        "horizon_s": (len(points) - 1) * step_ns / 1e9,
        "source_time_ns": str(item.source_ns),
        "frame_id": item.frame_id,
        "endpoint_m": numeric_vector(endpoint),
        "endpoint_relative_m": relative_position(relative),
    }


def observed_objects(state, config, mapping: dict, geometry, analysis=None) -> list:
    """Export all fresh observed objects without altering legacy relevance.

    Args: state/config define cutoff and freshness; mapping preserves legacy IDs;
        geometry is aligned with the fresh batch; analysis adds current relations.
    Returns: Independent rich records. Additional nearby flags include every class.
    """
    item = state.get("objects.tracked", config.max_age_s)
    if item is None or item.source_ns is None:
        return []
    batch = item.data
    matrix = to_ego_matrix(state, item.frame_id, item.source_ns, config.max_age_s)
    result = []
    for row in range(len(batch.ids)):
        record = compact_object(batch, row, geometry, item, mapping)
        classifications = classification_records(batch, row)
        distance = None if geometry is None else finite(geometry.distance[row])
        start, end = batch.footprint_offsets[row : row + 2]
        record.update(
            {
                "legacy_selected": record["legacy_object_id"] is not None,
                "nearby_context": (
                    None
                    if distance is None
                    else (distance <= config.analysis.maneuver_context_radius_m)
                ),
                "distance_m": distance,
                "classifications": classifications,
                "existence_probability": attribute_value(
                    batch, "existence_probability", row
                ),
                "shape": {
                    "type": attribute_value(batch, "shape_type", row),
                    "dimensions_m": numeric_vector(batch.dimensions[row]),
                    "footprint_object_m": [
                        numeric_vector(p) for p in batch.footprint[start:end]
                    ],
                },
                "velocity_object_mps": numeric_vector(batch.velocity[row]),
                "corridor_overlap": (
                    None
                    if not record["geometry_valid"]
                    else bool(geometry.corridor_overlap[row])
                ),
                "prediction": prediction_record(batch, row, item, matrix),
            }
        )
        if analysis is not None:
            record["predicted_conflict"] = analysis.predicted_conflict[row]
            record["legacy_relevance_reasons"] = list(analysis.reasons[row])
            history = analysis.context.history
            record["stationary_for_s"] = (
                None
                if history is None
                else finite(
                    history.motion_duration(
                        str(batch.ids[row]),
                        state.timestamp_ns,
                        config.stopped.max_stationary_speed_mps,
                    )
                )
            )
            record["stationary_duration_is_lower_bound"] = True
        result.append(record)
    return result


def historical_objects(state, config, mapping: dict, geometry) -> list:
    """Copy compact historical observations. Args: as observed_objects. Returns: list."""
    item = state.get("objects.tracked", config.max_age_s)
    if item is None or item.source_ns is None:
        return []
    return [
        compact_object(item.data, row, geometry, item, mapping)
        for row in range(len(item.data.ids))
    ]
