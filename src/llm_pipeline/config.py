"""Validated experiment settings and explicit variant combinations."""

from dataclasses import dataclass, field
import math
from pathlib import Path
import re

import yaml


def identifier(value: str) -> str:
    """Validate a portable resource/directory identifier.

    Args: value is an ID without a file suffix.
    Returns: The unchanged ID. Raises: ValueError for unsafe or empty names.
    """
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]*", value
    ):
        raise ValueError(f"Invalid identifier: {value!r}")
    return value


@dataclass(frozen=True)
class VariantConfig:
    """One controlled prompt experiment.

    Args: id names the variant; template/system_prompt/action_set reference versions;
        include_image requires an available camera frame when True.
    """

    id: str
    template: str
    system_prompt: str
    action_set: str
    include_image: bool = True

    def __post_init__(self) -> None:
        """Validate references. Args: None. Returns: None."""
        for value in (self.id, self.template, self.system_prompt, self.action_set):
            identifier(value)
        if type(self.include_image) is not bool:
            raise ValueError("include_image must be a boolean")


@dataclass(frozen=True)
class ModelConfig:
    """Backend-independent generation settings.

    Args: id selects an explicit model factory; max_tokens bounds output;
        temperature controls sampling; enable_thinking enables backend reasoning;
        thinking_budget optionally bounds thinking tokens.
    """

    id: str
    max_tokens: int = 2000
    temperature: float = 0.2
    enable_thinking: bool = False
    thinking_budget: int | None = None

    def __post_init__(self) -> None:
        """Validate generation limits. Args: None. Returns: None."""
        identifier(self.id)
        if type(self.max_tokens) is not int or self.max_tokens <= 0:
            raise ValueError("max_tokens must be a positive integer")
        if (
            isinstance(self.temperature, bool)
            or not math.isfinite(self.temperature)
            or self.temperature < 0
        ):
            raise ValueError("temperature must be finite and nonnegative")
        if type(self.enable_thinking) is not bool:
            raise ValueError("enable_thinking must be a boolean")
        if self.thinking_budget is not None:
            if (
                type(self.thinking_budget) is not int
                or not 0 < self.thinking_budget <= self.max_tokens
            ):
                raise ValueError("thinking_budget must be within 1..max_tokens")
            if not self.enable_thinking:
                raise ValueError("thinking_budget requires enable_thinking")


@dataclass(frozen=True)
class ExperimentConfig:
    """Complete experiment independent of ROS replay.

    Args: resources contains actions/ and system_prompts/; variants are explicit
        prompt combinations; models are run sequentially with all variants each.
    """

    resources: Path
    variants: tuple[VariantConfig, ...]
    models: tuple[ModelConfig, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        """Reject empty/ambiguous experiments. Args: None. Returns: None."""
        if not self.variants:
            raise ValueError("At least one variant is required")
        for entries in (self.variants, self.models):
            ids = [item.id for item in entries]
            if len(ids) != len(set(ids)):
                raise ValueError("Duplicate variant or model IDs")


def load_config(path: str | Path) -> ExperimentConfig:
    """Read an experiment with paths relative to its configuration file.

    Args: path points to a YAML document.
    Returns: Validated ExperimentConfig. Raises: ValueError for unknown settings.
    """

    path = Path(path).resolve()
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or set(document) - {
        "resources",
        "variants",
        "models",
    }:
        raise ValueError("Expected resources, variants and models in experiment YAML")
    return ExperimentConfig(
        resources=(path.parent / document["resources"]).resolve(),
        variants=tuple(VariantConfig(**item) for item in document["variants"]),
        models=tuple(ModelConfig(**item) for item in document.get("models", [])),
    )
