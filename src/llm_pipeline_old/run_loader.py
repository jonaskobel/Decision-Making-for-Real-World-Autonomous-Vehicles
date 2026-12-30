"""Reload exact saved model requests and responses for validation and review."""

import json
from pathlib import Path

from .types import PreparedPrompt, ModelResult


def load_prompt(root: Path, variant_id: str) -> PreparedPrompt:
    """Read a saved request without rerendering current template code.

    Args: root is a prepared run; variant_id names its prompt subdirectory.
    Returns: Original text, schema, image reference and provenance.
    """

    directory = root / "prompts" / variant_id
    manifest = json.loads((root / "prepared.json").read_text(encoding="utf-8"))
    provenance = json.loads((directory / "provenance.json").read_text(encoding="utf-8"))

    return PreparedPrompt(
        manifest["sample_id"],
        variant_id,
        (directory / "prompt.txt").read_text(encoding="utf-8"),
        root / "camera.jpg" if provenance["include_image"] else None,
        json.loads((directory / "response_schema.json").read_text(encoding="utf-8")),
        provenance,
    )


def load_result(path: Path) -> ModelResult:
    """Read a persisted generation.

    Args: path points to result.json.
    Returns: ModelResult without rerunning the model.
    """

    document = json.loads(path.read_text(encoding="utf-8"))

    return ModelResult(
        **{
            name: document[name]
            for name in ("model_id", "status", "raw_text", "elapsed_s", "error")
        },
        metadata=document.get("metadata", {}),
    )
