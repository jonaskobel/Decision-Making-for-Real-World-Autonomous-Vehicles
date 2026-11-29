"""Render concise current facts and optional actor-centric observed history."""

from ..formatting import output_instructions
from .context_facts import duration, number, selected_actors
from .context_history import history_records


MOTION_LABELS = {"moving_forward": "moving forward", "reversing": "reversing",
                 "moving": "moving", "stopped": "stopped"}


def speed_text(value) -> str:
    """Render measured m/s or an explicit unknown value."""
    value_text = number(value)
    return "unknown" if value_text == "unknown" else f"{value_text} m/s"


def offset_text(value, positive: str, negative: str, axis: str) -> str:
    """Describe a signed metre offset relative to the stated ego axes."""
    if number(value) == "unknown":
        return f"{axis} position unknown"
    label = positive if value > 0 else negative if value < 0 else axis
    return f"{number(abs(value))} m {label}"


def position_text(position: dict) -> str:
    """Use human-readable longitudinal and lateral offsets for object centres."""
    forward = offset_text(position.get("forward"), "ahead", "behind", "longitudinal")
    left = offset_text(position.get("left"), "left", "right", "lateral")
    return f"{forward}, {left}"


def low_speed_text(value) -> str:
    """Report a nonzero observed duration bound or an explicitly unknown duration."""
    bound = duration(value)
    if bound == "=unknown":
        return "; low-speed duration unknown"
    return "" if bound == ">=0s" else f"; low speed {bound}"


def ego_lines(sample) -> list[str]:
    """Keep observed ego state, planner intent and associated signal distinct."""
    ego = sample.extensions["ego"]
    measured = ego if ego.get("status") == "available" else {}
    state = MOTION_LABELS.get(measured.get("motion_state"), "unknown")
    motion = f"Speed: {speed_text(measured.get('speed_mps'))}; state: {state}"
    motion += low_speed_text(measured.get("stationary_for_s"))
    threshold = speed_text(ego.get("stationary_speed_threshold_mps"))
    plan = sample.extensions["planning_context"]
    intended_speed = plan.get("planned_speed_mps") if plan.get("status") == "available" else None
    signal = sample.scene.get("traffic_signal") or {}
    signal_state = signal.get("state") if signal.get("associated_with_ego") is True else None
    return [
        motion,
        f"Low speed / stopped means speed at most {threshold}. Durations are lower bounds.",
        f"Planner-intended speed: {speed_text(intended_speed)}; "
        f"ego-associated signal: {signal_state or 'unknown'}.",
    ]


def actor_line(actor: dict) -> str:
    """Report current object observations with geometry and motion in ego axes."""
    obj, extra = actor["scene"], actor["extra"]
    vx = number(extra.get("longitudinal_velocity_mps"))
    vy = number(extra.get("lateral_velocity_mps"))
    overlap = {True: "yes", False: "no", None: "unknown"}[extra.get("corridor_overlap")]
    return (f"{actor['id']} {obj.get('class', 'UNKNOWN')}: "
            f"{position_text(obj.get('relative_position_m') or {})}; "
            f"speed {speed_text(obj.get('speed_mps'))}; velocity FV/LV {vx}/{vy}"
            f"{low_speed_text(extra.get('stationary_for_s'))}; corridor overlap {overlap}.")


def object_lines(sample, actors: list[dict], structured: bool) -> list[str]:
    """Expose omitted context and render the selected groups without repeated labels."""
    source = sample.extensions.get("sources", {}).get("objects.tracked", {})
    if source.get("status") == "unavailable":
        return ["Current tracked-object source unavailable."]
    observed = len(sample.extensions["objects"])
    lines = [f"Showing {len(actors)} of {observed} tracked objects."]
    budget_omitted = sample.quality.get("object_selection", {}).get("omitted_count")
    if budget_omitted:
        lines.append(f"{budget_omitted} eligible objects omitted by the selection budget.")
    if not actors:
        return lines
    lines.append("Object centres. FV/LV are ground velocities along forward/left ego axes in m/s.")
    for group, label in (("direct", "Direct decision context"), ("environment", "Additional context")):
        entries = [actor_line(actor) for actor in actors if actor["group"] == group]
        if entries:
            lines.append(f"\n{label}:" if structured else f"{label}:")
            lines.extend(entries)
    return lines


def history_slot(row: dict) -> str:
    """Describe the selected scene time and distinguish the two source failures."""
    if row["status"] == "snapshot_unavailable":
        return f"near {number(row['requested_age_s'])} s ago: no scene snapshot"
    slot = f"{number(row['age_s'])} s ago"
    if not row["object_source_available"]:
        slot += ": object source unavailable"
    return slot


def history_cell(obj: dict) -> str:
    """Render one past observation, keeping valid speed when position is unknown."""
    if not obj["observed"]:
        return "track not observed"
    position = position_text(obj["position"]) if obj["position"] else "position unknown"
    return f"{position}, speed {speed_text(obj['speed_mps'])}"


def history_lines(sample, actors: list[dict]) -> list[str]:
    """Render oldest to newest snapshots by current alias for direct actors only."""
    direct = [actor for actor in actors if actor["group"] == "direct"]
    if not direct:
        return ["No direct decision objects selected for history."]
    rows = history_records(sample, direct, fixed_world_only=True)
    lines = ["Observed scenes, oldest first. Past positions use the current ego frame.",
             "Scene offsets: " + " | ".join(history_slot(row) for row in rows)]
    available = [row for row in rows if row.get("object_source_available")]
    for index, actor in enumerate(direct):
        cells = [f"{history_slot(row)}: {history_cell(row['objects'][index])}" for row in available]
        if cells:
            lines.append(" | ".join([actor["id"], *cells]))
    return lines


def prediction_lines(actors: list[dict]) -> list[str]:
    """Group spatial and time-aligned hints independently, without numeric path details."""
    if not actors:
        return ["No selected objects for prediction hints."]
    near = [actor["id"] for actor in actors if "predicted_path_near_corridor" in
            actor["scene"].get("relevance", {}).get("reasons", [])]
    lines = ["Predicted path near the reference corridor (spatial): " +
             (", ".join(near) if near else "none reported") + "."]
    for status, label in ((True, "possible"), (False, "checked, none found"), (None, "unknown")):
        ids = [actor["id"] for actor in actors if actor["extra"].get("predicted_conflict") is status]
        if ids:
            actors_text = "all listed objects" if len(ids) == len(actors) else ", ".join(ids)
            lines.append(f"Time-aligned conflict {label}: {actors_text}.")
    return lines


def build_prompt(sample, actions, system_prompt, *, include_history: bool, structured: bool) -> str:
    """Compose the v2 evidence sections and shared response contract."""
    actors = selected_actors(sample)
    sections = [
        ("TASK AND ACTIONS", [system_prompt.text.strip(), actions.document["text"].strip()]),
        ("EGO NOW", ego_lines(sample)),
        ("OBJECTS NOW", object_lines(sample, actors, structured)),
    ]
    if include_history:
        sections.append(("HISTORY", history_lines(sample, actors)))
    sections += [("PREDICTION", prediction_lines(actors)),
                 ("OUTPUT", [output_instructions(actions, sample).strip()])]
    return "\n\n".join(
        "\n".join([f"{index}. {title}" if structured else title, *lines])
        for index, (title, lines) in enumerate(sections, 1)
    )


def compact_history(sample, actions, system_prompt) -> str:
    """Render compact current facts and actor-centric history."""
    return build_prompt(sample, actions, system_prompt, include_history=True, structured=False)


def compact_current(sample, actions, system_prompt) -> str:
    """Render compact current facts for the balanced selection experiment."""
    return build_prompt(sample, actions, system_prompt, include_history=False, structured=False)


def structured_history(sample, actions, system_prompt) -> str:
    """Render the balanced selection and actor-centric history with numbered sections."""
    return build_prompt(sample, actions, system_prompt, include_history=True, structured=True)
