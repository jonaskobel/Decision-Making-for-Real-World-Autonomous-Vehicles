"""Ministral3CUDA wrapper; checkpoint selects the family size, matching the MLX API."""

from .cuda_vlm import CUDAVLM, GenerationOptions, ModelLoadOptions


class Ministral3CUDA(CUDAVLM):
    """Direct CUDA load/generate/unload lifecycle for ministral3 checkpoints."""

    family = "ministral3"
    default_checkpoint = "mistralai/Ministral-3-8B-Instruct-2512-BF16"
    model_types = ("mistral3",)
    supports_thinking = False

