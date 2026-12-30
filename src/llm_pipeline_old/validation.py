"""Load manual annotations and compare outputs without calculating quality KPIs."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator
import yaml

from .types import ModelResult, PreparedPrompt


def annotation_fields(response_schema: dict | None) -> list[str]:
    """Select the manual reference's minimum fields without changing the schema.

    Args: response_schema is the chosen contract, or None for legacy callers.
    Returns: Legacy decision fields, or all required fields of a newer contract.
    """
    legacy = ["scene_interpretation", "recommendation"]
    if response_schema is None or set(legacy).issubset(
        response_schema.get("properties", {})
    ):
        return legacy
    return list(response_schema["required"])


def annotation_draft(
    sample_id: str, action_set: str, response_schema: dict | None = None
) -> dict:
    """Prepare an empty manual annotation, never inferred from model output.

    Args: sample_id and action_set identify the evaluation contract;
        response_schema supplies its fields, defaulting to the legacy contract.
    Returns: A draft requiring a human description and expected decisions.
    """
    return {
        "schema_version": "1.0",
        "sample_id": sample_id,
        "action_set": action_set,
        "status": "draft",
        "description": "",
        "expected": {name: None for name in annotation_fields(response_schema)},
    }


def load_ground_truth(path: Path) -> dict | None:
    """Read a manual annotation.

    Args: path is a sample's ground_truth.yaml or a saved run snapshot.
    Returns: Annotation mapping, or None if absent.
    Raises: ValueError for malformed documents.
    """
    if not path.exists():
        return None
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError(f"Ground truth must be a YAML mapping: {path}")
    return document


def ground_truth_status(
    document: dict | None, prompt: PreparedPrompt
) -> tuple[str, list[str]]:
    """Check annotation identity, completeness and allowed expected values.

    Args: document is manual ground truth; prompt defines the action/schema version.
    Returns: Status and explanatory errors; incompatible sets are never scored.
    """
    if document is None:
        return "missing", []

    if document.get("schema_version") != "1.0":
        return "invalid", ["Unsupported ground-truth schema_version"]

    if document.get("sample_id") != prompt.sample_id:
        return "incompatible", ["Ground truth belongs to another sample"]

    if document.get("action_set") != prompt.provenance["action_set"]:
        return "incompatible", ["Ground truth refers to another action-set version"]

    if document.get("status") == "draft":
        return "draft", []

    if document.get("status") != "complete":
        return "invalid", ["Ground-truth status must be draft or complete"]

    expected = document.get("expected")

    if not isinstance(expected, dict):
        return "invalid", ["expected must be a mapping"]

    schema = dict(prompt.response_schema)
    schema["required"] = annotation_fields(prompt.response_schema)
    errors = schema_errors(expected, schema)

    if (
        not isinstance(document.get("description"), str)
        or not document["description"].strip()
    ):
        errors.append("A complete annotation needs a situation description")

    return ("invalid", errors) if errors else ("complete", [])


def reject_constant(value: str) -> None:
    """Reject nonstandard numeric JSON. Args: value is NaN/Infinity. Raises: ValueError."""

    raise ValueError(f"Non-finite JSON token: {value}")


def parse_output(text: str) -> tuple[dict | None, list[str]]:
    """Parse the requested JSON exactly, without repairing model answers.

    Args: text is the unmodified model response.
    Returns: Object and no errors, or None and a parsing error.
    """

    try:
        document = json.loads(text, parse_constant=reject_constant)
    except ValueError as error:
        return None, [f"Invalid JSON: {error}"]

    if not isinstance(document, dict):
        return None, ["Model output must be a JSON object"]

    return document, []


def schema_errors(document: dict, schema: dict) -> list[str]:
    """Explain contract violations.

    Args: document is parsed data; schema is the sample-bound output contract.
    Returns: Readable errors with field locations.
    """

    return [
        f"{'.'.join(map(str, error.absolute_path)) or 'output'}: {error.message}"
        for error in Draft202012Validator(schema).iter_errors(document)
    ]


def compare_output(
    result: ModelResult, prompt: PreparedPrompt, ground_truth: dict | None
) -> dict:
    """Compare an answer with manual expectations; no semantic score is assigned.

    Args: result is raw generation; prompt provides IDs/schema; ground_truth is
        manually maintained and is never used to build the model input.
    Returns: Parsing/contract diagnostics, annotation status and side-by-side rows.
    """

    parsed, errors = parse_output(result.raw_text)
    if parsed is not None:
        errors.extend(schema_errors(parsed, prompt.response_schema))
    status, annotation_errors = ground_truth_status(ground_truth, prompt)
    rows = []
    if status == "complete":
        rows = [
            {"field": name, "expected": expected, "actual": (parsed or {}).get(name)}
            for name, expected in ground_truth["expected"].items()
        ]
    return {
        "schema_version": "1.0",
        "generation_status": result.status,
        "output_schema_valid": not errors and result.status == "ok",
        "output_errors": errors,
        "parsed_output": parsed,
        "ground_truth_status": status,
        "ground_truth_errors": annotation_errors,
        "expected_description": (
            None if ground_truth is None else ground_truth.get("description")
        ),
        "model_explanation": None if parsed is None else parsed.get("explanation"),
        "comparison": rows,
        "metrics": None,
    }
