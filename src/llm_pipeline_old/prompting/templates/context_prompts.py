"""Compact and structured controlled context prompts with the same action contract."""

import json

from ..formatting import output_instructions
from .context_facts import (
    actor_text, ego_text, number, prediction_text, selected_actors, selection_text,
)
from .context_history import history_records, timestamp


LEGEND = (
    "Units: positions m, speeds m/s, durations s. f=forward and l=left from ego; "
    "positions are object centres. vx/vy are signed ground velocity along ego axes, "
    "not closing speed. >= is an observed duration lower bound. "
    "Corridor overlap is geometry, not an established stopping cause. "
    "Path proximity is not a collision. Missing observations are unknown, not clearance."
)


def history_lines(records: list[dict]) -> list[str]:
    """Describe only actual previous observations, keeping missing slots explicit."""
    lines = [
        "Observed past only. Historical positions use the CURRENT ego frame "
        "(ego motion compensated). Same IDs denote the same tracked objects. "
        "Missing observations do not prove disappearance; past observations alone "
        "do not establish a current hazard."
    ]
    for record in records:
        if record["status"] == "snapshot_unavailable":
            lines.append(f"requested_age={number(record['requested_age_s'])}s: unavailable")
            continue
        age = number(record["age_s"])
        lines.append(f"age={age}s ego_speed_then={number(record.get('ego_speed_mps'))}m/s")
        for obj in record["objects"]:
            if not obj["observed"]:
                lines.append(f"{obj['id']}: not_observed_in_snapshot")
                continue
            position = obj["position"] or {}
            line = (f"{obj['id']}: f={number(position.get('forward'))} "
                    f"l={number(position.get('left'))} speed={number(obj['speed_mps'])}")
            reason = obj.get("position_unavailable_reason")
            if reason:
                line += f" position_unknown={reason}"
            lines.append(line)
    return lines


def object_lines(actors: list[dict], structured: bool) -> list[str]:
    """Keep actor facts equal while optionally grouping direct/environment context."""
    if not actors:
        return ["No actors selected; this is not proof of an empty road."]
    if not structured:
        return [actor_text(actor) for actor in actors]
    lines = []
    for group, title in (("direct", "Direct decision context"),
                         ("environment", "Additional environment context")):
        entries = [actor_text(actor) for actor in actors if actor["group"] == group]
        lines.append(title + ":")
        lines.extend(entries or ["none selected"])
    return lines


def build_context_prompt(sample, actions, system_prompt, *, include_history: bool,
                         structured: bool) -> str:
    """Compose selected current evidence, optional history and separate predictions."""
    actors = selected_actors(sample)
    decision_ns = timestamp(sample.scene.get("decision_time_ns"))
    if decision_ns is None:
        raise ValueError("Context prompts need an integer decision_time_ns")
    heading = "TASK AND ACTIONS" if structured else "TASK/ACTIONS"
    sections = [heading + "\n" + system_prompt.text.strip() + "\n" + actions.document["text"].strip()
                + "\n" + LEGEND,
                "EGO NOW\n" + ego_text(sample),
                "OBJECTS NOW\n" + selection_text(sample, actors) + "\n" +
                "\n".join(object_lines(actors, structured))]
    if include_history:
        sections.append("HISTORY\n" + "\n".join(history_lines(history_records(sample, actors))))
    predictions = [prediction_text(actor, decision_ns) for actor in actors]
    sections.append("PREDICTION\n" + "\n".join(predictions or ["No selected actors."]))
    allowed = json.dumps(list(sample.object_ids), separators=(",", ":"))
    sections.append("OUTPUT\n" + output_instructions(actions, sample) +
                    "\nAllowed supporting_object_ids from CURRENT objects only: " + allowed)
    if structured:
        sections = [f"{index}. {section}" for index, section in enumerate(sections, 1)]
    return "\n\n".join(sections)


def compact_history(sample, actions, system_prompt) -> str:
    """Render compact current facts and two requested older observations."""
    return build_context_prompt(sample, actions, system_prompt,
                                include_history=True, structured=False)


def compact_current(sample, actions, system_prompt) -> str:
    """Render current facts only, isolating the changed scene selection profile."""
    return build_context_prompt(sample, actions, system_prompt,
                                include_history=False, structured=False)


def structured_history(sample, actions, system_prompt) -> str:
    """Render grouped current facts and the same short measured history."""
    return build_context_prompt(sample, actions, system_prompt,
                                include_history=True, structured=True)
