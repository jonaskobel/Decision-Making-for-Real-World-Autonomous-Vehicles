"""Small factual view for context experiments; selection remains in the scene pipeline."""

import math


def number(value) -> str:
    """Format finite measured numbers, preserving unknown values and tiny speeds."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "unknown"
    return f"{value:.3g}" if math.isfinite(value) else "unknown"


def truth(value) -> str:
    """Describe a supplied three-valued observation without inventing clearance."""
    if value is True:
        return "true"
    if value is False:
        return "false"
    return "unknown"


def duration(value, lower_bound: bool = True) -> str:
    """Render seconds without rounding an observed lower bound upward."""
    if number(value) == "unknown":
        return "=unknown"
    if lower_bound:
        value = math.floor(value * 100) / 100
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return (">=" if lower_bound else "=") + text + "s"


def require_context(sample) -> None:
    """Reject legacy-only exports rather than silently manufacturing history."""
    context = sample.extensions
    if context.get("schema_version") != "1.0":
        raise ValueError("Context templates require sample extensions 1.0; re-export the sample")
    for key in ("ego", "planning_context", "history"):
        if not isinstance(context.get(key), dict):
            raise ValueError(f"Context templates require extensions.{key}")
    if not isinstance(context.get("objects"), list):
        raise ValueError("Context templates require extensions.objects")
    if context.get("decision_time_ns") != sample.scene.get("decision_time_ns"):
        raise ValueError("Context and selected scene have different decision times")


def selected_actors(sample) -> list[dict]:
    """Join only explicitly selected scene objects to their richer observations."""
    require_context(sample)
    by_id = {}
    for obj in sample.extensions["objects"]:
        identity = obj.get("legacy_object_id")
        if identity is None:
            continue
        if identity in by_id:
            raise ValueError(f"Duplicate context alias: {identity}")
        by_id[identity] = obj
    selection = sample.quality.get("object_selection", {})
    context_tracks = set(selection.get("context_track_ids", []))
    result, used_tracks = [], set()
    for scene_obj in sample.objects:
        identity = scene_obj["id"]
        extra = by_id.get(identity)
        if extra is None or not extra.get("track_id"):
            raise ValueError(f"No tracked context observation for selected object {identity}")
        track = extra["track_id"]
        if track in used_tracks:
            raise ValueError("Selected context contains duplicate track identities")
        used_tracks.add(track)
        reasons = scene_obj.get("relevance", {}).get("reasons", [])
        direct = any(reason in reasons for reason in (
            "occupies_reference_corridor", "predicted_path_near_corridor",
            "possible_timed_conflict", "trigger_anchor",
        ))
        group = "direct" if direct and track not in context_tracks else "environment"
        result.append({"id": identity, "track_id": track, "scene": scene_obj,
                       "extra": extra, "group": group})
    return result


def selection_text(sample, actors) -> str:
    """Expose selection bounds and omissions without listing omitted actors or UUIDs."""
    selection = sample.quality.get("object_selection", {})
    observed = len(sample.extensions["objects"])
    omitted = max(0, observed - len(actors))
    policy = selection.get("policy", "legacy_relevance")
    capped = selection.get("omitted_count")
    return (f"selection={policy}; selected={len(actors)}; observed={observed}; "
            f"not_in_prompt={omitted}; budget_omitted={number(capped)}")


def ego_text(sample) -> str:
    """State measured ego motion and planner intent as separate observations."""
    ego = sample.extensions["ego"]
    valid = ego.get("status") == "available"
    speed = ego.get("speed_mps") if valid else None
    motion = ego.get("motion_state") if valid else None
    wait = ego.get("stationary_for_s") if valid else None
    planned = sample.extensions["planning_context"]
    intent = planned.get("planned_speed_mps") if planned.get("status") == "available" else None
    distance = planned.get("nearest_point_distance_m") if planned.get("status") == "available" else None
    signal = sample.scene.get("traffic_signal", {})
    state = signal.get("state") if signal.get("associated_with_ego") is True else None
    return (
        f"speed={number(speed)}m/s; state={motion or 'unknown'}; "
        f"observed_stopped_for{duration(wait)}; "
        f"stopped_threshold={number(ego.get('stationary_speed_threshold_mps'))}m/s\n"
        f"planner_intended_speed={number(intent)}m/s at_point_distance={number(distance)}m "
        f"(planner intent, not the required action); ego_signal={state or 'unknown'}; "
        f"front_image_attached={truth(sample.camera.get('attached_to_prompt'))}"
    )


def actor_text(actor: dict) -> str:
    """Describe current object centres and ground velocities with neutral relations."""
    obj, extra = actor["scene"], actor["extra"]
    position = obj.get("relative_position_m", {})
    overlap = extra.get("corridor_overlap")
    return (
        f"{actor['id']} {obj.get('class', 'UNKNOWN')} group={actor['group']} "
        f"f={number(position.get('forward'))} l={number(position.get('left'))} "
        f"speed={number(obj.get('speed_mps'))} "
        f"vx={number(extra.get('longitudinal_velocity_mps'))} "
        f"vy={number(extra.get('lateral_velocity_mps'))} "
        f"observed_stopped_for{duration(extra.get('stationary_for_s'))} "
        f"corridor_overlap={truth(overlap)}"
    )


def prediction_text(actor: dict, decision_ns: int) -> str:
    """Report already available predictions separately from measured history."""
    from .context_history import timestamp

    obj, extra = actor["scene"], actor["extra"]
    reasons = obj.get("relevance", {}).get("reasons", [])
    proximity = "reported" if "predicted_path_near_corridor" in reasons else "not_reported"
    line = (f"{actor['id']} path_near_corridor={proximity}; "
            f"possible_timed_conflict={truth(extra.get('predicted_conflict'))}")
    prediction = extra.get("prediction")
    if not prediction:
        return line + "; numeric_path=unavailable"
    source_ns = timestamp(prediction.get("source_time_ns"))
    if source_ns is None or source_ns > decision_ns:
        return line + "; numeric_path=unavailable_source_time"
    age = (decision_ns - source_ns) / 1e9
    horizon = prediction.get("horizon_s")
    remaining = None if number(horizon) == "unknown" else max(0.0, horizon - age)
    timing = (f"; observation_age={number(age)}s; "
              f"horizon_from_observation={number(horizon)}s; "
              f"remaining_horizon={number(remaining)}s")
    if remaining == 0.0:
        return line + timing + "; numeric_path=expired"
    endpoint = prediction.get("endpoint_relative_m") or {}
    return (line + f"; selected_path_confidence={number(prediction.get('confidence'))}" + timing + "; "
            f"endpoint_f={number(endpoint.get('forward'))} "
            f"endpoint_l={number(endpoint.get('left'))}")
