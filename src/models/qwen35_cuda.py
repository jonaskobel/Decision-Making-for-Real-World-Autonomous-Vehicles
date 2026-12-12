"""Qwen35CUDA wrapper; checkpoint selects the family size, matching the MLX API."""

from .cuda_vlm import CUDAVLM, GenerationOptions, ModelLoadOptions


class Qwen35CUDA(CUDAVLM):
    """Direct CUDA load/generate/unload lifecycle for qwen35 checkpoints."""

    family = "qwen35"
    default_checkpoint = "Qwen/Qwen3.5-4B"
    model_types = ("qwen3_5",)
    supports_thinking = True

