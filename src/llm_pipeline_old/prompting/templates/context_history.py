"""Choose actual prior observations and express them in the current ego frame."""

import numpy as np

from scenes.analysis.geometry import transform_matrix, transform_points

HISTORY_AGES_S = (4.0, 2.0)
HISTORY_TOLERANCE_S = 0.75
FIXED_WORLD_FRAMES = frozenset({"map", "odom"})


def timestamp(value) -> int | None:
    """Read explicit integer nanoseconds; malformed values remain unknown."""
    if isinstance(value, bool):
        return None
    try:
        result = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if str(result) == str(value) else None


def choose_snapshots(snapshots: list, decision_ns: int) -> list[dict]:
    """Select distinct observed scenes near t-4s and t-2s, with actual ages.

    Args: snapshots are stored scenes; decision_ns is the current cutoff.
    Returns: One record per requested age, containing a scene or explicit absence.
    No interpolation, extrapolation, duplicate scene or future scene is produced.
    """
    candidates = []
    for snapshot in snapshots:
        time_ns = timestamp(snapshot.get("timestamp_ns"))
        if time_ns is None or time_ns >= decision_ns:
            continue
        candidates.append((time_ns, (decision_ns - time_ns) / 1e9, snapshot))
    selected, used = [], set()
    for requested_age in HISTORY_AGES_S:
        eligible = [
            item
            for item in candidates
            if item[0] not in used
            and abs(item[1] - requested_age) <= HISTORY_TOLERANCE_S
        ]
        chosen = min(
            eligible,
            key=lambda item: (abs(item[1] - requested_age), item[0]),
            default=None,
        )
        if chosen is None:
            selected.append({"requested_age_s": requested_age, "snapshot": None})
            continue
        used.add(chosen[0])
        selected.append(
            {
                "requested_age_s": requested_age,
                "age_s": chosen[1],
                "timestamp_ns": chosen[0],
                "snapshot": chosen[2],
            }
        )
    return selected


def current_ego_transform(ego: dict) -> tuple[str | None, np.ndarray | None]:
    """Build current ego-from-world only for an explicitly valid recorded pose."""
    pose = ego.get("pose") or {}
    frame = pose.get("frame_id")
    if (
        ego.get("status") != "available"
        or ego.get("pose_valid") is not True
        or not frame
    ):
        return None, None
    try:
        position = np.asarray(pose.get("position_m"), dtype=float)
        if position.shape != (3,) or not np.isfinite(position).all():
            return None, None
        matrix = transform_matrix(position, pose.get("orientation_xyzw"))
        return frame, np.linalg.inv(matrix)
    except (TypeError, ValueError, np.linalg.LinAlgError):
        return None, None


def historical_position(obj: dict, frame, matrix) -> tuple[dict | None, str | None]:
    """Transform an actual old position; never assume an unavailable frame link."""
    pose = obj.get("pose") or {}
    if matrix is None:
        return None, "current_ego_pose_unavailable"
    if pose.get("frame_id") != frame:
        return None, "frame_mismatch"
    try:
        points = np.asarray(pose.get("position_m"), dtype=float)
    except (TypeError, ValueError):
        return None, "invalid_position"
    if points.shape != (3,) or not np.isfinite(points).all():
        return None, "invalid_position"
    point = transform_points(points.reshape(1, 3), matrix)[0]
    return {"forward": float(point[0]), "left": float(point[1])}, None


def historical_source_available(snapshot: dict, time_ns: int) -> bool:
    """Check that object observations were valid and already received then."""
    source = snapshot.get("sources", {}).get("objects.tracked", {})
    if source.get("status") != "available":
        return False
    source_ns = timestamp(source.get("source_time_ns"))
    received_ns = timestamp(source.get("received_time_ns"))
    return (
        source_ns is not None
        and received_ns is not None
        and (source_ns <= time_ns and received_ns <= time_ns)
    )


def history_records(
    sample, actors: list[dict], *, fixed_world_only: bool = False
) -> list[dict]:
    """Join current selected actors to at most two actual past scenes by track ID.

    Args: sample supplies extensions and cutoff; actors are the current prompt actors.
        fixed_world_only restricts compensation to the known world frames map/odom.
    Returns: Rows with current IDs, actual ages and current-ego-frame positions.
    Historical absence is not interpreted as physical disappearance.
    """
    decision_ns = timestamp(sample.scene.get("decision_time_ns"))
    if decision_ns is None:
        raise ValueError("Context prompts need an integer decision_time_ns")
    frame, matrix = current_ego_transform(sample.extensions["ego"])
    snapshots = sample.extensions["history"].get("snapshots", [])
    rows = []
    for selection in choose_snapshots(snapshots, decision_ns):
        snapshot = selection["snapshot"]
        if snapshot is None:
            rows.append(
                {
                    "requested_age_s": selection["requested_age_s"],
                    "status": "snapshot_unavailable",
                    "objects": [],
                }
            )
            continue
        usable = historical_source_available(snapshot, selection["timestamp_ns"])
        by_track = {obj["track_id"]: obj for obj in snapshot.get("objects", [])}
        objects = []
        for actor in actors:
            old = by_track.get(actor["track_id"]) if usable else None
            position, reason = (None, "not_observed_in_snapshot")
            if old is not None:
                if (
                    fixed_world_only
                    and frame is not None
                    and frame not in FIXED_WORLD_FRAMES
                ):
                    reason = "fixed_world_frame_unavailable"
                else:
                    position, reason = historical_position(old, frame, matrix)
            objects.append(
                {
                    "id": actor["id"],
                    "observed": old is not None,
                    "position": position,
                    "position_unavailable_reason": reason,
                    "speed_mps": None if old is None else old.get("speed_mps"),
                }
            )
        speed = snapshot.get("ego", {}).get("speed_mps")
        rows.append(
            {
                "age_s": selection["age_s"],
                "status": "observed_snapshot",
                "object_source_available": usable,
                "ego_speed_mps": speed,
                "objects": objects,
            }
        )
    return rows
