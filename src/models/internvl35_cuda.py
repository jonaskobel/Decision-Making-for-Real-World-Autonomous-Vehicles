"""InternVL35CUDA wrapper; checkpoint selects the family size, matching the MLX API."""

from .cuda_vlm import CUDAVLM, GenerationOptions, ModelLoadOptions


class InternVL35CUDA(CUDAVLM):
    """Direct CUDA load/generate/unload lifecycle for internvl35 checkpoints."""

    family = "internvl35"
    default_checkpoint = "OpenGVLab/InternVL3_5-4B-HF"
    model_types = ("internvl",)
    # The pinned HF templates do not expose enable_thinking, even though the
    # language backbone is Qwen3. Do not claim that this knob is honored.
    supports_thinking = False
    # Match Qwen3's non-thinking assistant prefix while keeping InternVL's
    # multimodal template and all image-token conventions intact.
    assistant_prefill = "<think>\n\n</think>\n\n"

