"""Readable scene facts: one measurement per line and descriptive relevance terms."""

from collections.abc import Mapping
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

from scenes.types import SampleData
from ...types import ActionSet, SystemPrompt
from ..formatting import output_instructions

RELEVANCE_LABELS = {
    "inside_influence_sector": "influence sector",
    "nearby_maneuver_context": "nearby",
    "occupies_reference_corridor": "corridor overlap",
    "predicted_path_near_corridor": "predicted path near corridor",
    "possible_timed_conflict": "possible timed conflict",
    "invalid_geometry": "invalid geometry",
}
TRIGGER_NOTE = "This object triggered the sample."


def measurement(value: float | int, *, signed: bool = False) -> str:
    """Round a measurement without hiding small nonzero values or their signs.

    Args: value is finite; signed requests an explicit positive sign.
    Returns: One decimal, or one significant digit below the usual resolution.
    """
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError("Readable measurements must be finite")
    quantum = Decimal("0.1")
    if number and abs(number) < Decimal("0.05"):
        quantum = Decimal(1).scaleb(number.adjusted())
    rounded = number.quantize(quantum, rounding=ROUND_HALF_UP)
    if not rounded:
        rounded = abs(rounded)
    text = format(rounded, "f")
    return "+" + text if signed and rounded >= 0 else text


def duration(value: float | int, lower_bound: bool | None, *, ego: bool = False) -> str:
    """Describe a recorded duration while preserving positive lower bounds.

    Args: value is seconds; lower_bound selects conservative truncation;
        ego requests the approved 0.0s waiting-time wording at zero.
    Returns: Seconds, prefixed by 'at least' for a positive observed lower bound.
    """
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise ValueError("Readable durations must be finite and nonnegative")
    if not number:
        return "0.0s" if ego else "0s"
    quantum = min(Decimal("0.01"), Decimal(1).scaleb(number.adjusted()))
    rounding = ROUND_DOWN if lower_bound is True else ROUND_HALF_UP
    text = format(number.quantize(quantum, rounding=rounding), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    prefix = "at least " if lower_bound is True else ""
    return prefix + text + "s"


def section(title: str, lines: list[str]) -> str:
    """Render populated sections. Args: title and factual lines. Returns: Text or empty."""
    return title + "\n" + "\n".join(lines) if lines else ""


def describe_optional(title: str, source: Mapping, labels: dict[str, str]) -> str:
    """Describe available route/lane facts without filling unknown values.

    Args: title identifies the context; source contains facts; labels names them.
    Returns: Readable lines retaining known false and zero values.
    """
    lines = []
    for name, label in labels.items():
        value = source.get(name)
        if value is None:
            continue
        if isinstance(value, bool):
            text = "yes" if value else "no"
        else:
            text = str(value).lower().replace("_", " ")
        lines.append(f"{label}: {text}")
    return section(title, lines)


def describe_ego(sample: SampleData) -> str:
    """Describe ego motion and the supplied selected blocker references.

    Args: sample provides speed and waiting facts.
    Returns: EGO lines without recomputing blockers or inferring their cause.
    """
    ego = sample.scene.get("ego") or {}
    waiting = sample.scene.get("ego_waiting") or {}
    lines = []
    if ego.get("speed_mps") is not None:
        lines.append(f"speed {measurement(ego['speed_mps'])}m/s")
    if waiting.get("time_waiting_in_seconds") is not None:
        text = duration(
            waiting["time_waiting_in_seconds"],
            waiting.get("duration_is_lower_bound"),
            ego=True,
        )
        lines.append("waiting for " + text)
    blockers = waiting.get("blocking_object_ids")
    if blockers is not None:
        text = ", ".join(blockers) if blockers else "none selected"
        lines.append("objects blocking: " + text)
    return section("EGO", lines)


def describe_object(obj: Mapping) -> str:
    """Describe one selected actor with spatial words and unchanged identity.

    Args: obj contains observed measurements and upstream relevance reasons.
    Returns: One block; no lane, class or conflict is inferred from its position.
    """
    kind = obj.get("class")
    title = "id " + obj["id"]
    if kind is not None:
        title += ": " + ("unknown object" if kind == "UNKNOWN" else kind.lower())
    lines = [title]
    position = obj.get("relative_position_m") or {}
    for name, positive, negative in (
        ("forward", "ahead", "behind"),
        ("left", "left", "right"),
    ):
        value = position.get(name)
        if value is not None:
            lines.append(
                f"{measurement(abs(value))}m {positive if value >= 0 else negative}"
            )
    incomplete_xy = position.get("forward") is None or position.get("left") is None
    if incomplete_xy and obj.get("distance_m") is not None:
        lines.append(f"distance {measurement(obj['distance_m'])}m")
    if obj.get("speed_mps") is not None:
        lines.append(f"total speed: {measurement(obj['speed_mps'])}m/s")
    if obj.get("longitudinal_velocity_mps") is not None:
        text = measurement(obj["longitudinal_velocity_mps"], signed=True)
        lines.append(f"velocity along ego heading: {text}m/s")
    if obj.get("stationary_for_s") is not None:
        text = duration(
            obj["stationary_for_s"], obj.get("stationary_duration_is_lower_bound")
        )
        lines.append("stationary for " + text)
    for name, label in (("lane", "lane"), ("predicted_conflict", "predicted conflict")):
        if obj.get(name) is not None:
            value = obj[name]
            if isinstance(value, bool):
                text = "yes" if value else "no"
            else:
                text = str(value).lower().replace("_", " ")
            lines.append(f"{label}: {text}")
    if obj.get("activity_cues"):
        cues = [cue.replace("_", " ") for cue in obj["activity_cues"]]
        lines.append("activity: " + ", ".join(cues))
    reasons = (obj.get("relevance") or {}).get("reasons")
    if reasons is not None:
        labels = [
            RELEVANCE_LABELS.get(reason, reason.replace("_", " "))
            for reason in reasons
            if reason != "trigger_anchor"
        ]
        if labels or not reasons:
            lines.append(
                "ego relation: " + (", ".join(labels) if labels else "none reported")
            )
        if "trigger_anchor" in reasons:
            lines.append(TRIGGER_NOTE)
    return "\n".join(lines)


def describe_signal(traffic: Mapping) -> str:
    """Separate ego-associated signal state from planner context.

    Args: traffic contains measured state, association and optional reference.
    Returns: Minimal TRAFFIC SIGNAL lines; raw status/observations never set color.
    """
    if not traffic:
        return ""
    lines = []
    reference = traffic.get("planner_reference_distance_m")
    if reference is not None:
        text = measurement(reference)
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        lines.append(f"planner reference distance {text}m")
    state = traffic.get("state")
    associated = traffic.get("associated_with_ego") is True
    ego_state = str(state).lower() if state is not None and associated else "unknown"
    lines.append("ego signal state " + ego_state)
    if state is not None and not associated:
        lines.append(f"unassigned signal state {str(state).lower()}")
    stopline = traffic.get("distance_to_stop_line_m")
    if stopline is not None:
        lines.append(f"measured stop-line distance {measurement(stopline)}m")
    if reference is not None:
        lines.append("The planner reference is not a measured stop-line distance.")
    return section("TRAFFIC SIGNAL", lines)


def describe_scene(sample: SampleData, *, single_line_objects: bool = False) -> str:
    """Build readable evidence with arbitrary actor count and optional lane facts.

    Args: sample is immutable relevant-only data; single_line_objects folds each
        actor block into one line, including its sample-trigger note.
    Returns: Populated sections; unknown optional values and export metadata omitted.
    """
    scene = sample.scene
    route = describe_optional(
        "ROUTE",
        scene.get("route") or {},
        {
            "direction": "direction",
            "number_of_total_lanes": "total lanes",
            "number_of_lanes_in_same_direction": "lanes in ego direction",
            "left_lane_available": "left lane available",
        },
    )
    left = describe_optional(
        "LEFT LANE",
        scene.get("left_lane") or {},
        {
            "same_direction": "same direction",
            "legal_for_ego": "legal for ego",
            "clear_to_stop_line": "clear to stop line",
            "rear_gap_safe": "rear gap safe",
            "predicted_conflict": "predicted conflict",
        },
    )
    descriptions = [describe_object(obj) for obj in sample.objects]
    if single_line_objects:
        descriptions = [" ".join(text.splitlines()) for text in descriptions]
        objects = "OBJECTS\n" + "\n".join(descriptions)
    else:
        objects = "OBJECTS\n\n" + "\n\n".join(descriptions)
    if not sample.objects:
        objects = "OBJECTS\nNo objects selected as relevant."
    return "\n\n".join(
        part
        for part in (
            describe_ego(sample),
            route,
            left,
            objects,
            describe_signal(scene.get("traffic_signal") or {}),
        )
        if part
    )


def build_prompt(
    sample: SampleData,
    actions: ActionSet,
    system_prompt: SystemPrompt,
    *,
    single_line_objects: bool = False,
) -> str:
    """Compose the versioned readable prompt without model calls or input writes.

    Args: sample supplies facts; actions/system_prompt are literal resources;
        single_line_objects selects the optional compact object layout.
    Returns: SYSTEM, scene facts, ACTIONS and short OUTPUT; no serialized schema.
    """
    system = system_prompt.text.strip()
    if sample.camera.get("attached_to_prompt") is False:
        system += "\nNo front image is attached; use the scene description only."
    return "\n\n".join(
        (
            "SYSTEM\n" + system,
            describe_scene(sample, single_line_objects=single_line_objects),
            "ACTIONS\n" + actions.document["text"].strip(),
            "OUTPUT\n" + output_instructions(actions, sample).strip(),
        )
    )


def build_single_line_prompt(
    sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt
) -> str:
    """Render one line per actor through the shared readable formatter.

    Args: sample/actions/system_prompt use the standard template contract.
    Returns: The same evidence and instructions with compact object blocks.
    """
    return build_prompt(sample, actions, system_prompt, single_line_objects=True)
