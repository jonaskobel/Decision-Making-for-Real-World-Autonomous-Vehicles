"""Pinned GGUF files available for session selection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GGUFModel:
    """A model ID and its weight file and optional vision projector."""

    id: str
    checkpoint: str
    revision: str
    model_file: str
    projector_file: str | None


MODELS = {
    "qwen38_27b_gguf": GGUFModel(
        id="qwen38_27b_gguf",
        checkpoint="unsloth/Qwen3.8-27B-GGUF",
        revision="4af51b3542f775b0a8e4b310bfb3f17e01c306c9",
        model_file="Qwen3.8-27B-UD-IQ4_XS.gguf",
        projector_file="mmproj-BF16.gguf",
    ),
}
