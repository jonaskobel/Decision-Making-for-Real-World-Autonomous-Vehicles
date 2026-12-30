"""Load complete system instructions and action definitions by explicit ID."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
import yaml

from ..config import identifier
from ..types import ActionSet, SystemPrompt


def read_response_schema(document: dict, action_path: Path) -> dict:
    """Read exactly one inline schema or local JSON schema file.

    Args: document is the action YAML; action_path locates its resource directory.
    Returns: Schema content, subsequently validated by ActionSetLoader.
    Raises: ValueError for ambiguous sources, invalid paths or malformed JSON.
    """
    if ("response_schema" in document) == ("response_schema_file" in document):
        raise ValueError("Action set needs exactly one response_schema or response_schema_file")
    if "response_schema" in document:
        return document["response_schema"]

    reference = document["response_schema_file"]
    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("response_schema_file must be a nonempty relative path")
    root = action_path.parent.resolve()
    relative = Path(reference)
    schema_path = (root / relative).resolve()
    if relative.is_absolute() or not schema_path.is_relative_to(root):
        raise ValueError("response_schema_file must stay inside the action directory")
    try:
        return json.loads(schema_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in response_schema_file {reference}: {error.msg}") from error


class SystemPromptLoader:
    """Versioned Markdown instruction loader. Args: directory contains ID.md files."""

    def __init__(self, directory: Path):
        """Store resource root. Args: directory is explicit. Returns: None."""
        self.directory = directory

    def load(self, reference: str) -> SystemPrompt:
        """Load one complete instruction body.

        Args: reference is the versioned filename stem.
        Returns: SystemPrompt. Raises: ValueError for empty instruction files.
        """
        text = (self.directory / f"{identifier(reference)}.md").read_text(
            encoding="utf-8"
        )
        if not text.strip():
            raise ValueError(f"Empty system prompt: {reference}")
        return SystemPrompt(reference, text)


class ActionSetLoader:
    """Versioned decision loader. Args: directory contains ID.yaml files."""

    def __init__(self, directory: Path):
        """Store resource root. Args: directory is explicit. Returns: None."""
        self.directory = directory

    def load(self, reference: str) -> ActionSet:
        """Load definitions and check their output-schema contract.

        Args: reference identifies the action-set version.
        Returns: ActionSet. Raises: ValueError for mismatched IDs or contracts.
        """
        path = self.directory / f"{identifier(reference)}.yaml"
        document = yaml.safe_load(path.read_text(encoding="utf-8"))

        if not isinstance(document, dict) or document.get("id") != reference:
            raise ValueError(f"Action-set ID mismatch: {reference}")
        if not isinstance(document.get("text"), str) or not document["text"].strip():
            raise ValueError("Action set needs a complete text definition")

        instructions = document.get("output_instructions")
        if "output_instructions" in document and (
            not isinstance(instructions, str) or not instructions.strip()
        ):
            raise ValueError("output_instructions must be nonempty text when supplied")

        schema = read_response_schema(document, path)
        if not isinstance(schema, dict) or schema.get("type") != "object":
            raise ValueError("Action set needs an object response_schema")
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            raise ValueError(
                f"Invalid action-set response_schema: {error.message}"
            ) from error

        properties = schema.get("properties")
        required = schema.get("required")
        if not properties or not required:
            raise ValueError(
                "Action-set response_schema needs properties and required fields"
            )
        if not set(required).issubset(properties):
            raise ValueError("Required response fields must be declared in properties")

        references = properties.get("supporting_object_ids")
        if "supporting_object_ids" in properties and (
            not isinstance(references, dict) or references.get("type") != "array"
        ):
            raise ValueError("supporting_object_ids must be an array when present")

        document["response_schema"] = schema
        return ActionSet(reference, document)
