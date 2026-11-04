"""Load complete system instructions and action definitions by explicit ID."""

from pathlib import Path

from jsonschema import Draft202012Validator
import yaml

from ..config import identifier
from ..types import ActionSet, SystemPrompt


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

        schema = document["response_schema"]
        Draft202012Validator.check_schema(schema)

        for name in ("recommendation", "scene_interpretation"):
            values = schema.get("properties", {}).get(name, {}).get("enum")
            if not values:
                raise ValueError(f"Action set needs an enum for {name}")

        if "supporting_object_ids" not in schema.get("properties", {}):
            raise ValueError("Action set needs supporting_object_ids")

        return ActionSet(reference, document)
