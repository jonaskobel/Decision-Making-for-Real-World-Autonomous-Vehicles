"""Shared presentation rules; no relevance or maneuver decisions."""

from copy import deepcopy
import json

from scene_pipeline.types import SampleData
from ..types import ActionSet


def json_text(value: object) -> str:
    """Format strict JSON. Args: value is JSON-compatible. Returns: Indented text."""
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)


def value_text(value: object) -> str:
    """Preserve unknowns and booleans. Args: value is a fact. Returns: Compact text."""
    if value is None:
        return "unknown"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def describe_fields(title: str, fields: dict) -> str:
    """Render a factual section without omitting null values.

    Args: title labels the section; fields maps field names to measured values.
    Returns: A heading and one factual line per field.
    """
    lines = [f"- {name}: {value_text(value)}" for name, value in fields.items()]
    return title + "\n" + "\n".join(lines)


def describe_object(obj: dict) -> str:
    """Describe one actor. Args: obj is a selected object record. Returns: Factual text."""
    return describe_fields(f"OBJECT {obj['id']}", obj)


def describe_objects(sample: SampleData) -> str:
    """Describe every supplied relevant actor with its unchanged ID.

    Args: sample contains the shared selected object list.
    Returns: Object descriptions or an explicit empty-selection statement.
    """
    if not sample.objects:
        return "OBJECTS\nNo objects selected as relevant; this is not proof of an empty road."
    return "\n\n".join(describe_object(dict(obj)) for obj in sample.objects)


def describe_context(sample: SampleData) -> str:
    """Describe timing, uncertainty and actual image delivery.

    Args: sample contains measurement, camera and selection metadata.
    Returns: Three factual sections.
    """
    measurement = dict(sample.scene["analysis"])
    measurement["decision_time_ns"] = sample.scene["decision_time_ns"]
    return "\n\n".join(
        (
            describe_fields("MEASUREMENT CONTEXT", measurement),
            describe_fields("CAMERA CONTEXT", dict(sample.camera)),
            describe_fields("SELECTION QUALITY", dict(sample.quality)),
        )
    )


def response_schema(actions: ActionSet, object_ids: tuple[str, ...]) -> dict:
    """Bind allowed object references without changing the shared action set.

    Args: actions owns the schema; object_ids are the selected sample identities.
    Returns: Independent schema; an optional reference list allows only these IDs.
    """
    schema = deepcopy(actions.document["response_schema"])
    references = schema["properties"].get("supporting_object_ids")
    if references is not None:
        references["items"] = (
            {"type": "string", "enum": list(object_ids)} if object_ids else False
        )
    return schema


def output_instructions(actions: ActionSet, sample: SampleData) -> str:
    """Render a short declared contract or embed the schema for legacy resources.

    Args: actions supplies decisions; sample supplies valid reference IDs.
    Returns: Declared instructions, or strict JSON instructions with the bound schema.
    """
    if "output_instructions" in actions.document:
        return actions.document["output_instructions"]
    schema = response_schema(actions, sample.object_ids)
    if actions.document.get("compact_schema") is True:
        schema_text = json.dumps(
            schema, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        )
    else:
        schema_text = json_text(schema)
    return "Return only valid JSON matching this schema:\n" + schema_text
