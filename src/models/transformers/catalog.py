"""Pinned Transformers checkpoints available for session selection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TransformersModel:
    """A model ID and its exact Hugging Face checkpoint."""

    id: str
    checkpoint: str
    revision: str


MODELS = {
    "qwen35_4b_cuda": TransformersModel(
        id="qwen35_4b_cuda",
        checkpoint="Qwen/Qwen3.5-4B",
        revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
    ),
}
