"""Gemma4CUDA wrapper; checkpoint selects the family size, matching the MLX API."""

from .cuda_vlm import CUDAVLM, GenerationOptions, ModelLoadOptions


class Gemma4CUDA(CUDAVLM):
    """Direct CUDA load/generate/unload lifecycle for gemma4 checkpoints."""

    family = "gemma4"
    default_checkpoint = "google/gemma-4-E4B-it"
    model_types = ("gemma4", "gemma4_unified",)
    supports_thinking = True

    def _attention_implementation(self, config) -> str | dict[str, str]:
        """Keep the chosen text/vision backend while using eager for Gemma audio.

        Transformers constructs the audio tower even for text-only requests.
        Its Gemma4AudioModel does not support SDPA or Flash Attention.
        """
        requested = super()._attention_implementation(config)
        if getattr(config, "audio_config", None) is not None:
            return {"": requested, "audio_config": "eager"}
        return requested

