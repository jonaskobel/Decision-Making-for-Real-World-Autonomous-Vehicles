"""LLaVAOneVisionCUDA wrapper; checkpoint selects the family size, matching the MLX API."""

from .cuda_vlm import CUDAVLM, GenerationOptions, ModelLoadOptions


class LLaVAOneVisionCUDA(CUDAVLM):
    """Direct CUDA load/generate/unload lifecycle for llava_onevision checkpoints."""

    family = "llava_onevision"
    default_checkpoint = "llava-hf/llava-onevision-qwen2-7b-ov-hf"
    model_types = ("llava_onevision",)
    supports_thinking = False

