"""Sparse decision facts with short names and one line per relevant object."""

import json

from scene_pipeline.types import SampleData
from ...types import ActionSet, SystemPrompt
from ..formatting import output_instructions


def select_fields(source: dict, aliases: dict[str, str]) -> dict:
    """Rename selected facts without changing them.

    Args: source contains observed fields; aliases maps short names to source names.
    Returns: A new dictionary, including unknowns for subsequent compaction.
    """
    return {short: source.get(name) for short, name in aliases.items()}


def compact_value(value: object) -> object:
    """Omit unknown mapping fields and shorten numbers without shifting arrays.

    Args: value is a JSON-compatible fact or container.
    Returns: Independent data; floats have three significant digits. False, zero,
        empty lists and positional null placeholders retain their meaning.
    """
    if isinstance(value, dict):
        fields = {key: compact_value(item) for key, item in value.items()}
        return {key: item for key, item in fields.items()
                if item is not None and item != {}}
    if isinstance(value, list):
        return [compact_value(item) for item in value]
    if isinstance(value, float):
        rounded = float(format(value, ".3g"))
        return int(rounded) if rounded.is_integer() else rounded
    return value


def compact_object(obj: dict) -> dict:
    """Select short actor facts, preserving direction and unknown lane semantics.

    Args: obj is one relevant object with a sample-local ID.
    Returns: Named sparse facts; distance is a fallback for incomplete XY position.
    """
    fields = select_fields(obj, {"id": "id", "class": "class"})
    if fields["class"] is not None:
        fields["class"] = fields["class"].lower()
    position = obj.get("relative_position_m") or {}
    fields.update(select_fields(position, {"f": "forward", "l": "left"}))
    if fields["f"] is None or fields["l"] is None:
        fields["d"] = obj.get("distance_m")
    fields.update(select_fields(obj, {
        "lane": "lane", "v": "speed_mps",
        "vx": "longitudinal_velocity_mps", "stop": "stationary_for_s",
        "stop_lb": "stationary_duration_is_lower_bound",
        "block": "blocks_ego_corridor", "conflict": "predicted_conflict",
        "cues": "activity_cues",
    }))
    if fields["cues"] == []:
        del fields["cues"]
    return fields


def compact_data(sample: SampleData) -> dict:
    """Build a presentation snapshot, not a replacement for the source SampleData.

    Args: sample supplies relevant objects, context and actual image attachment.
    Returns: Short sections with unknown dictionary fields omitted. Input facts,
        IDs, full numeric precision and provenance remain unchanged in the source.
    """
    scene = sample.scene
    ego = select_fields(scene.get("ego") or {}, {"v": "speed_mps", "gear": "gear"})
    ego.update(select_fields(scene.get("ego_waiting") or {}, {
        "wait": "time_waiting_in_seconds", "wait_lb": "duration_is_lower_bound",
        "blockers": "blocking_object_ids",
    }))
    context = select_fields(scene.get("analysis") or {}, {
        "corridor": "corridor_source", "horizon": "horizon_s", "map": "map_available",
    })
    context.update(select_fields(dict(sample.quality), {
        "geometry": "geometry_available", "uncertain_excluded": "excluded_uncertain_count",
    }))
    sections = {
        "ego": ego,
        "route": select_fields(scene.get("route") or {}, {
            "dir": "direction", "lanes": "number_of_total_lanes",
            "same_dir_lanes": "number_of_lanes_in_same_direction",
            "left_available": "left_lane_available",
        }),
        "left": select_fields(scene.get("left_lane") or {}, {
            "same_dir": "same_direction", "legal": "legal_for_ego",
            "clear_to_stopline": "clear_to_stop_line", "rear_safe": "rear_gap_safe",
            "conflict": "predicted_conflict",
        }),
        "signal": select_fields(scene.get("traffic_signal") or {}, {
            "state": "state", "stopline": "distance_to_stop_line_m",
            "ref": "planner_reference_distance_m", "obs": "observations",
            "ego": "associated_with_ego",
        }),
        "intersection": select_fields(scene.get("intersection") or {}, {
            "present": "present", "d": "distance_m",
            "planner_geometry": "planner_geometry_available",
        }),
        "context": context,
        "camera": select_fields(dict(sample.camera), {
            "attached": "attached_to_prompt", "age": "age_s",
        }),
        "objects": [compact_object(dict(obj)) for obj in sample.objects],
    }
    compacted = {}
    for name, fields in sections.items():
        value = compact_value(fields)
        if value != {}:
            compacted[name] = value
    return compacted


def describe_fields(fields: dict) -> str:
    """Render named sparse values, folding true duration lower bounds into >=.

    Args: fields contains one compact section or object, without null fields.
    Returns: Space-separated facts; false bound flags stay explicit.
    """
    parts = []
    for name, value in fields.items():
        if name in ("stop_lb", "wait_lb") and value is True and name[:-3] in fields:
            continue
        operator = ">=" if name in ("stop", "wait") and fields.get(name + "_lb") is True else "="
        text = value if isinstance(value, str) else json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
        parts.append(f"{name}{operator}{text}")
    return " ".join(parts)


def describe_scene(sample: SampleData) -> str:
    """Describe the same selected actors with short context and no repeated prose.

    Args: sample is an immutable relevant-only snapshot.
    Returns: One line per available section and actor; objects=[] is explicit.
    """
    data = compact_data(sample)
    objects = data.pop("objects")
    lines = [f"{name} {describe_fields(fields)}" for name, fields in data.items()]
    lines.append("objects:" if objects else "objects=[]")
    for obj in objects:
        fields = {name: value for name, value in obj.items() if name not in ("id", "class")}
        lines.append(" ".join(filter(None, (
            obj["id"], obj.get("class", ""), describe_fields(fields),
        ))))
    return "\n".join(lines)


def build_prompt(sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt) -> str:
    """Compose the opt-in action-only prompt without serializing its schema.

    Args: sample supplies facts; actions/system_prompt are versioned resources.
    Returns: Short controls and sparse facts; image provenance stays explicit.
    """
    return "\n".join((
        system_prompt.text.strip(), actions.document["text"].strip(),
        describe_scene(sample), output_instructions(actions, sample).strip(),
    ))
