"""Small shared contracts for prompt construction and model execution."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from scene_pipeline.types import SampleData


@dataclass(frozen=True)
class SystemPrompt:
    """Versioned instruction document.

    Args: reference identifies the version; text is its complete instruction body.
    """

    reference: str
    text: str


@dataclass(frozen=True)
class ActionSet:
    """Versioned decision vocabulary.

    Args: reference identifies the version; document holds definitions and JSON schema.
    """

    reference: str
    document: dict


TemplateFunction = Callable[[SampleData, ActionSet, SystemPrompt], str]


@dataclass(frozen=True)
class Template:
    """Explicitly registered formatter.

    Args: reference identifies the version; render is a pure three-argument function.
        include_extensions explicitly exposes additional saved observations.
    """

    reference: str
    render: TemplateFunction
    include_extensions: bool = False


@dataclass(frozen=True)
class LoadedSample:
    """One completed sample on disk.

    Args: sample_id is its identity; directory is the source; data contains prompt
        facts; image is the optional legacy front image; manifest is provenance.
        images maps all available saved views without attaching them to a model.
    """

    sample_id: str
    directory: Path
    data: SampleData
    image: Path | None
    manifest: dict
    images: dict[str, Path] = field(default_factory=dict)


@dataclass(frozen=True)
class PreparedPrompt:
    """One exact model request and its reproducibility records.

    Args: sample_id/variant_id identify the request; text is the complete prompt;
        image is optional; response_schema is bound to the sample IDs;
        provenance records resources, hashes and source snapshots.
    """

    sample_id: str
    variant_id: str
    text: str
    image: Path | None
    response_schema: dict
    provenance: dict


@dataclass(frozen=True)
class ModelResult:
    """Unmodified generation output, including partial text on failure.

    Args: model_id identifies weights; status is ok/error; raw_text is accumulated
        output; elapsed_s measures image decoding and generation, excluding model
        loading; error describes a technical failure, if any.
    """

    model_id: str
    status: str
    raw_text: str
    elapsed_s: float
    error: str | None = None
    metadata: dict = field(default_factory=dict)


class ModelSession(Protocol):
    """Minimal adapter contract; instances own their loaded model resources."""

    model_id: str

    def load(self) -> None:
        """Load weights once. Args: None. Returns: None."""
        ...

    def generate(self, prompt: PreparedPrompt) -> Iterator[str]:
        """Generate chunks. Args: prompt is a prepared request. Yields: Text chunks."""
        ...

    def unload(self) -> None:
        """Release model resources. Args: None. Returns: None."""
        ...
