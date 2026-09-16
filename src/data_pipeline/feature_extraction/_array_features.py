"""Pure feature projections for array-shaped ROS messages in the EDGAR bags.

These functions do not synchronize topics or infer collisions, route relevance,
track age, or vehicle-relative coordinates. Geometry remains in the message's
frame. Numeric summaries are accompanied by selected per-element records so
downstream code can associate objects and inspect the underlying evidence.
Binary image, mesh, and point-cloud payloads are never copied here.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from math import hypot, isfinite
from typing import Any
from uuid import UUID

MOVING_SPEED_THRESHOLD_MPS = 0.1
STOP_SPEED_THRESHOLD_MPS = 0.01
_MISSING = object()
_CLASS_NAMES = {
    0: "unknown",
    1: "car",
    2: "truck",
    3: "bus",
    4: "trailer",
    5: "motorcycle",
    6: "bicycle",
    7: "pedestrian",
}


def _get(value: Any, name: str, default: Any = _MISSING) -> Any:
    """Read required fields strictly, permitting explicit optional fields."""
    if isinstance(value, Mapping):
        if default is _MISSING:
            return value[name]
        return value.get(name, default)
    if default is _MISSING:
        return getattr(value, name)
    return getattr(value, name, default)


def _number(value: Any) -> float | None:
    number = float(value)
    return number if isfinite(number) else None


def _integer(value: Any) -> int:
    # ROS ``byte`` fields may be decoded as an integer or a one-byte buffer.
    if isinstance(value, (bytes, bytearray)):
        if len(value) != 1:
            raise ValueError("Expected exactly one byte for an integer field")
        return value[0]
    return int(value)


def _xyz(value: Any) -> dict[str, float | None]:
    return {axis: _number(_get(value, axis)) for axis in ("x", "y", "z")}


def _quaternion(value: Any) -> dict[str, float | None]:
    return {axis: _number(_get(value, axis)) for axis in ("x", "y", "z", "w")}


def _pose(value: Any) -> dict[str, object]:
    return {
        "position": _xyz(_get(value, "position")),
        "orientation": _quaternion(_get(value, "orientation")),
    }


def _covariance(value: Any) -> tuple[float | None, ...]:
    return tuple(_number(element) for element in value)


def _stamp_ns(value: Any) -> int:
    return int(_get(value, "sec")) * 1_000_000_000 + int(_get(value, "nanosec"))


def _header(value: Any) -> dict[str, object]:
    return {
        "stamp_ns": _stamp_ns(_get(value, "stamp")),
        "frame_id": str(_get(value, "frame_id")),
    }


def _uuid(value: Any) -> str:
    # UUID validation rejects truncated identifiers rather than fabricating IDs.
    return str(UUID(bytes=bytes(_get(value, "uuid"))))


def _motion(value: Any) -> dict[str, object]:
    return {
        "linear": _xyz(_get(value, "linear")),
        "angular": _xyz(_get(value, "angular")),
    }


def _planar_speed(twist: Any) -> float | None:
    linear = _get(twist, "linear")
    x, y = _number(_get(linear, "x")), _number(_get(linear, "y"))
    return hypot(x, y) if x is not None and y is not None else None


def _shape(value: Any) -> dict[str, object]:
    return {
        "type": int(_get(value, "type")),
        "dimensions_m": _xyz(_get(value, "dimensions")),
        "footprint": tuple(_xyz(p) for p in _get(_get(value, "footprint"), "points")),
    }


def _classification(value: Any) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "label": int(_get(item, "label")),
            "probability": _number(_get(item, "probability")),
        }
        for item in value
    )


def _object_record(value: Any, kind: str) -> dict[str, object]:
    kinematics = _get(value, "kinematics")
    predicted = kind == "predicted"
    pose_field = "initial_pose_with_covariance" if predicted else "pose_with_covariance"
    twist_field = (
        "initial_twist_with_covariance" if predicted else "twist_with_covariance"
    )
    pose = _get(kinematics, pose_field)
    twist = _get(kinematics, twist_field)
    has_twist = bool(_get(kinematics, "has_twist")) if kind == "detected" else None
    speed = _planar_speed(_get(twist, "twist")) if has_twist is not False else None
    has_position_covariance = (
        bool(_get(kinematics, "has_position_covariance"))
        if kind == "detected"
        else None
    )
    has_twist_covariance = (
        bool(_get(kinematics, "has_twist_covariance")) if kind == "detected" else None
    )
    result: dict[str, object] = {
        "object_id": None if kind == "detected" else _uuid(_get(value, "object_id")),
        "existence_probability": _number(_get(value, "existence_probability")),
        "classification": _classification(_get(value, "classification")),
        "pose": _pose(_get(pose, "pose")),
        "pose_covariance": (
            None
            if has_position_covariance is False
            else _covariance(_get(pose, "covariance"))
        ),
        "has_position_covariance": has_position_covariance,
        "orientation_availability": (
            None if predicted else int(_get(kinematics, "orientation_availability"))
        ),
        "has_twist": has_twist,
        "has_twist_covariance": has_twist_covariance,
        "twist": None if has_twist is False else _motion(_get(twist, "twist")),
        "twist_covariance": (
            None
            if has_twist is False or has_twist_covariance is False
            else _covariance(_get(twist, "covariance"))
        ),
        "speed_xy_mps": speed,
        # This means usable for our planar arithmetic, not validated ground truth.
        "velocity_valid": speed is not None,
        "velocity_validity_basis": (
            "has_twist_and_finite_xy"
            if kind == "detected"
            else "finite_xy_no_availability_flag"
        ),
        "is_stationary_reported": (
            bool(_get(kinematics, "is_stationary")) if kind == "tracked" else None
        ),
        "shape": _shape(_get(value, "shape")),
    }
    if kind != "detected":
        accel_field = (
            "initial_acceleration_with_covariance"
            if predicted
            else "acceleration_with_covariance"
        )
        acceleration = _get(kinematics, accel_field)
        result["acceleration"] = _motion(_get(acceleration, "accel"))
        result["acceleration_covariance"] = _covariance(
            _get(acceleration, "covariance")
        )
    if predicted:
        result["predicted_paths"] = tuple(
            _predicted_path(p) for p in _get(kinematics, "predicted_paths")
        )
    return result


def _predicted_path(value: Any) -> dict[str, object]:
    poses = tuple(_pose(p) for p in _get(value, "path"))
    time_step_ns = _stamp_ns(_get(value, "time_step"))
    return {
        "confidence": _number(_get(value, "confidence")),
        "time_step_ns": time_step_ns,
        "time_step_s": time_step_ns * 1e-9,
        "point_count": len(poses),
        "horizon_s": (len(poses) - 1) * time_step_ns * 1e-9 if poses else None,
        "poses": poses,
    }


def _extract_objects(message: Any, kind: str) -> dict[str, object]:
    objects = tuple(_object_record(obj, kind) for obj in _get(message, "objects"))
    speeds = [obj["speed_xy_mps"] for obj in objects if obj["speed_xy_mps"] is not None]
    existence = [
        obj["existence_probability"]
        for obj in objects
        if obj["existence_probability"] is not None
    ]
    labels: Counter[int] = Counter()
    unclassified_count = 0
    for obj in objects:
        classifications = [
            c for c in obj["classification"] if c["probability"] is not None
        ]
        if classifications:
            labels[max(classifications, key=lambda c: c["probability"])["label"]] += 1
        else:
            unclassified_count += 1
    result: dict[str, object] = {
        "frame_id": str(_get(_get(message, "header"), "frame_id")),
        "object_count": len(objects),
        "velocity_valid_count": len(speeds),
        "velocity_unavailable_count": len(objects) - len(speeds),
        "moving_count": sum(speed > MOVING_SPEED_THRESHOLD_MPS for speed in speeds),
        "low_speed_count": sum(speed <= MOVING_SPEED_THRESHOLD_MPS for speed in speeds),
        "moving_speed_threshold_mps": MOVING_SPEED_THRESHOLD_MPS,
        "max_speed_xy_mps": max(speeds, default=None),
        "min_existence_probability": min(existence, default=None),
        "mean_existence_probability": (
            sum(existence) / len(existence) if existence else None
        ),
        "unclassified_count": unclassified_count,
        "other_class_count": sum(
            count for label, count in labels.items() if label not in _CLASS_NAMES
        ),
        "objects": objects,
    }
    result.update(
        {f"{name}_count": labels[label] for label, name in _CLASS_NAMES.items()}
    )
    if kind == "tracked":
        result["stationary_reported_count"] = sum(
            obj["is_stationary_reported"] for obj in objects
        )
    if kind == "predicted":
        result["predicted_path_count"] = sum(
            len(obj["predicted_paths"]) for obj in objects
        )
        result["objects_without_predicted_paths_count"] = sum(
            not obj["predicted_paths"] for obj in objects
        )
    return result


def extract_detected_objects(message: Any) -> dict[str, object]:
    """Detections with explicit twist/covariance availability; no invented IDs."""
    return _extract_objects(message, "detected")


def extract_tracked_objects(message: Any) -> dict[str, object]:
    """Track observations; lifecycle features require a later temporal pass."""
    return _extract_objects(message, "tracked")


def extract_predicted_objects(message: Any) -> dict[str, object]:
    """Initial object state and each confidence-weighted predicted pose path."""
    return _extract_objects(message, "predicted")


def _path_point(value: Any, trajectory: bool) -> dict[str, object]:
    # PathWithLaneId uses a PathPoint wrapper; the recorded Path uses PathPoint directly.
    point = _get(value, "point", value)
    result: dict[str, object] = {
        "pose": _pose(_get(point, "pose")),
        "longitudinal_velocity_mps": _number(_get(point, "longitudinal_velocity_mps")),
        "lateral_velocity_mps": _number(_get(point, "lateral_velocity_mps")),
        "heading_rate_rps": _number(_get(point, "heading_rate_rps")),
    }
    if trajectory:
        result.update(
            {
                "time_from_start_ns": _stamp_ns(_get(point, "time_from_start")),
                "acceleration_mps2": _number(_get(point, "acceleration_mps2")),
                "front_wheel_angle_rad": _number(_get(point, "front_wheel_angle_rad")),
                "rear_wheel_angle_rad": _number(_get(point, "rear_wheel_angle_rad")),
            }
        )
    else:
        result["is_final"] = bool(_get(point, "is_final"))
        lane_ids = _get(value, "lane_ids", None)
        result["lane_ids"] = (
            None if lane_ids is None else tuple(str(int(i)) for i in lane_ids)
        )
    return result


def _extract_path(message: Any, trajectory: bool) -> dict[str, object]:
    points = tuple(_path_point(p, trajectory) for p in _get(message, "points"))
    longitudinal = [
        p["longitudinal_velocity_mps"]
        for p in points
        if p["longitudinal_velocity_mps"] is not None
    ]
    cumulative: float | None = 0.0
    first_stop: float | None = None
    first_stop_index: int | None = None
    previous = None
    for index, point in enumerate(points):
        position = point["pose"]["position"]
        if position["x"] is None or position["y"] is None:
            cumulative = None
        elif previous is not None and cumulative is not None:
            cumulative += hypot(
                position["x"] - previous["x"], position["y"] - previous["y"]
            )
        previous = position
        vx, vy = point["longitudinal_velocity_mps"], point["lateral_velocity_mps"]
        if (
            first_stop_index is None
            and vx is not None
            and vy is not None
            and hypot(vx, vy) <= STOP_SPEED_THRESHOLD_MPS
        ):
            first_stop, first_stop_index = cumulative, index
    result: dict[str, object] = {
        "frame_id": str(_get(_get(message, "header"), "frame_id")),
        "point_count": len(points),
        "length_m": cumulative,
        "min_longitudinal_velocity_mps": min(longitudinal, default=None),
        "max_longitudinal_velocity_mps": max(longitudinal, default=None),
        "reverse_velocity_point_count": sum(
            v < -STOP_SPEED_THRESHOLD_MPS for v in longitudinal
        ),
        "first_stop_path_distance_m": first_stop,
        "first_stop_point_index": first_stop_index,
        "stop_speed_threshold_mps": STOP_SPEED_THRESHOLD_MPS,
        "points": points,
    }
    if trajectory:
        result["last_time_from_start_s"] = (
            points[-1]["time_from_start_ns"] * 1e-9 if points else None
        )
    else:
        result["left_bound"] = tuple(_xyz(p) for p in _get(message, "left_bound"))
        result["right_bound"] = tuple(_xyz(p) for p in _get(message, "right_bound"))
        result["left_bound_point_count"] = len(result["left_bound"])
        result["right_bound_point_count"] = len(result["right_bound"])
    return result


def extract_trajectory(message: Any) -> dict[str, object]:
    """XY arc length and stop distance from point zero, never from ego position."""
    return _extract_path(message, True)


def extract_path(message: Any) -> dict[str, object]:
    """Reference/candidate path geometry and bounds without feasibility claims."""
    return _extract_path(message, False)


def _cooperation(value: Any) -> tuple[dict[str, object], ...] | None:
    if value is None:
        return None
    return tuple(
        {
            "uuid": _uuid(_get(item, "uuid")),
            "autonomous_decision": int(_get(_get(item, "autonomous"), "decision")),
            "cooperator_decision": int(_get(_get(item, "cooperator"), "decision")),
            "cancellable": bool(_get(item, "cancellable")),
        }
        for item in value
    )


def _factor(value: Any) -> dict[str, object]:
    return {
        "status": int(_get(value, "status")),
        "behavior": str(_get(value, "behavior")),
        "sequence": _get(value, "sequence", None),
        "detail": str(_get(value, "detail")),
        "cooperation": _cooperation(_get(value, "cooperation", None)),
    }


def extract_velocity_factors(message: Any) -> dict[str, object]:
    factors = []
    for value in _get(message, "factors"):
        record = _factor(value)
        record.update(
            {
                "pose": _pose(_get(value, "pose")),
                "distance_m": _number(_get(value, "distance")),
            }
        )
        factors.append(record)
    forward = [
        f["distance_m"]
        for f in factors
        if f["distance_m"] is not None and f["distance_m"] >= 0
    ]
    return {
        "factor_count": len(factors),
        "approaching_count": sum(f["status"] == 1 for f in factors),
        "stopped_count": sum(f["status"] == 2 for f in factors),
        "nearest_nonnegative_factor_distance_m": min(forward, default=None),
        "factors": tuple(factors),
    }


def extract_steering_factors(message: Any) -> dict[str, object]:
    factors = []
    for value in _get(message, "factors"):
        record = _factor(value)
        record.update(
            {
                "poses": tuple(_pose(p) for p in _get(value, "pose")),
                "distances_m": tuple(_number(d) for d in _get(value, "distance")),
                "direction": int(_get(value, "direction")),
            }
        )
        factors.append(record)
    return {
        "factor_count": len(factors),
        "approaching_count": sum(f["status"] == 1 for f in factors),
        "turning_count": sum(f["status"] == 3 for f in factors),
        "left_count": sum(f["direction"] == 1 for f in factors),
        "right_count": sum(f["direction"] == 2 for f in factors),
        "straight_count": sum(f["direction"] == 3 for f in factors),
        "factors": tuple(factors),
    }


def extract_cooperate_status(message: Any) -> dict[str, object]:
    statuses = tuple(
        {
            "stamp_ns": _stamp_ns(_get(value, "stamp")),
            "uuid": _uuid(_get(value, "uuid")),
            "module_type": int(_get(_get(value, "module"), "type")),
            "safe_reported": bool(_get(value, "safe")),
            "requested": bool(_get(value, "requested")),
            "command_status": int(_get(_get(value, "command_status"), "type")),
            "state": int(_get(_get(value, "state"), "type")),
            "auto_mode": bool(_get(value, "auto_mode")),
            "start_distance_m": _number(_get(value, "start_distance")),
            "finish_distance_m": _number(_get(value, "finish_distance")),
        }
        for value in _get(message, "statuses")
    )
    return {
        "status_count": len(statuses),
        "safe_reported_count": sum(s["safe_reported"] for s in statuses),
        "requested_count": sum(s["requested"] for s in statuses),
        "activated_count": sum(s["command_status"] == 1 for s in statuses),
        "manual_mode_count": sum(not s["auto_mode"] for s in statuses),
        "waiting_for_execution_count": sum(s["state"] == 0 for s in statuses),
        "statuses": statuses,
    }


def _light_element(value: Any) -> dict[str, object]:
    return {
        "color": int(_get(value, "color")),
        "shape": int(_get(value, "shape")),
        "status": int(_get(value, "status")),
        "confidence": _number(_get(value, "confidence")),
    }


def _lights_summary(
    records: tuple[dict[str, object], ...], solid_on: int, flashing: int
) -> dict[str, object]:
    elements = [element for record in records for element in record["elements"]]
    confidence = [
        element["confidence"]
        for element in elements
        if element["confidence"] is not None
    ]
    return {
        "signal_count": len(records),
        "element_count": len(elements),
        "red_element_count": sum(e["color"] == 1 for e in elements),
        "green_element_count": sum(e["color"] == 3 for e in elements),
        "solid_on_element_count": sum(e["status"] == solid_on for e in elements),
        "flashing_element_count": sum(e["status"] == flashing for e in elements),
        "min_element_confidence": min(confidence, default=None),
        "signals": records,
    }


def extract_traffic_light_array(message: Any) -> dict[str, object]:
    """tier4 light enums differ from autoware groups; IDs remain exact strings."""
    records = tuple(
        {
            "traffic_light_id": str(int(_get(signal, "traffic_light_id"))),
            "traffic_light_type": int(_get(signal, "traffic_light_type")),
            "elements": tuple(_light_element(e) for e in _get(signal, "elements")),
        }
        for signal in _get(message, "signals")
    )
    result = _lights_summary(records, solid_on=16, flashing=17)
    result["enum_schema"] = "tier4_perception_msgs/TrafficLightElement"
    return result


def extract_traffic_light_groups(message: Any) -> dict[str, object]:
    records = tuple(
        {
            "traffic_light_group_id": str(int(_get(group, "traffic_light_group_id"))),
            "elements": tuple(_light_element(e) for e in _get(group, "elements")),
        }
        for group in _get(message, "traffic_light_groups")
    )
    result = _lights_summary(records, solid_on=2, flashing=3)
    result["enum_schema"] = "autoware_perception_msgs/TrafficLightElement"
    return result


def _color(value: Any) -> dict[str, float | None]:
    return {channel: _number(_get(value, channel)) for channel in ("r", "g", "b", "a")}


def _marker(value: Any) -> dict[str, object]:
    return {
        "header": _header(_get(value, "header")),
        "namespace": str(_get(value, "ns")),
        "id": str(int(_get(value, "id"))),
        "type": int(_get(value, "type")),
        "action": int(_get(value, "action")),
        "pose": _pose(_get(value, "pose")),
        "scale": _xyz(_get(value, "scale")),
        "color": _color(_get(value, "color")),
        "lifetime_ns": _stamp_ns(_get(value, "lifetime")),
        "frame_locked": bool(_get(value, "frame_locked")),
        "text": str(_get(value, "text")),
        "points": tuple(_xyz(p) for p in _get(value, "points")),
        "mesh_resource": str(_get(value, "mesh_resource")),
    }


def _marker_summary(markers: tuple[dict[str, object], ...]) -> dict[str, object]:
    return {
        "marker_count": len(markers),
        "add_or_modify_count": sum(m["action"] == 0 for m in markers),
        "delete_count": sum(m["action"] == 2 for m in markers),
        "delete_all_count": sum(m["action"] == 3 for m in markers),
        "text_marker_count": sum(m["type"] == 9 for m in markers),
        "point_count": sum(len(m["points"]) for m in markers),
        "markers": markers,
    }


def extract_markers(message: Any) -> dict[str, object]:
    """RViz update records, not a reconstructed scene or semantic stop reasons."""
    return _marker_summary(tuple(_marker(value) for value in _get(message, "markers")))


def extract_marker(message: Any) -> dict[str, object]:
    return _marker_summary((_marker(message),))


def _diagnostic(value: Any) -> dict[str, object]:
    return {
        "level": _integer(_get(value, "level")),
        "name": str(_get(value, "name")),
        "message": str(_get(value, "message")),
        "hardware_id": str(_get(value, "hardware_id")),
        # Preserve repeated keys and their original string values.
        "values": tuple(
            {"key": str(_get(item, "key")), "value": str(_get(item, "value"))}
            for item in _get(value, "values")
        ),
    }


def _diagnostics_summary(statuses: tuple[dict[str, object], ...]) -> dict[str, object]:
    levels = [s["level"] for s in statuses]
    return {
        "status_count": len(statuses),
        "ok_count": levels.count(0),
        "warn_count": levels.count(1),
        "error_count": levels.count(2),
        "stale_count": levels.count(3),
        "unknown_level_count": sum(level not in (0, 1, 2, 3) for level in levels),
        "max_reported_level": max(levels, default=None),
        "statuses": statuses,
    }


def extract_diagnostics(message: Any) -> dict[str, object]:
    return _diagnostics_summary(
        tuple(_diagnostic(status) for status in _get(message, "status"))
    )


def extract_diagnostic_status(message: Any) -> dict[str, object]:
    return _diagnostics_summary((_diagnostic(message),))


def extract_transforms(message: Any) -> dict[str, object]:
    """Retain per-transform time and frames; TFMessage has no common header."""
    records = tuple(
        {
            "header": _header(_get(value, "header")),
            "child_frame_id": str(_get(value, "child_frame_id")),
            "translation_m": _xyz(_get(_get(value, "transform"), "translation")),
            "rotation": _quaternion(_get(_get(value, "transform"), "rotation")),
        }
        for value in _get(message, "transforms")
    )
    return {"transform_count": len(records), "transforms": records}


__all__ = [
    "extract_detected_objects",
    "extract_tracked_objects",
    "extract_predicted_objects",
    "extract_trajectory",
    "extract_path",
    "extract_velocity_factors",
    "extract_steering_factors",
    "extract_cooperate_status",
    "extract_traffic_light_array",
    "extract_traffic_light_groups",
    "extract_markers",
    "extract_marker",
    "extract_diagnostics",
    "extract_diagnostic_status",
    "extract_transforms",
]
