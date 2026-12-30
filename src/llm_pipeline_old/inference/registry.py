"""Explicit factories for the registered MLX, CUDA and GGUF model backends."""

from collections.abc import Callable, Iterator

from PIL import Image

from ..config import ModelConfig
from ..types import ModelSession, PreparedPrompt


class MLXSession:
    """Own one existing wrapper and its generation options.

    Args: config contains generation settings; wrapper/options_type are imported
        lazily by the selected factory.
    """

    def __init__(self, config: ModelConfig, wrapper: type, options_type: type):
        """Store dependencies without loading weights. Args: config and wrapper types. Returns: None."""
        defaults = ModelConfig(id=config.id)
        cuda_only = (
            "checkpoint",
            "revision",
            "quantization",
            "dtype",
            "device",
            "attn_implementation",
            "local_files_only",
            "cache_dir",
            "trust_remote_code",
            "bnb_double_quant",
            "top_p",
            "top_k",
            "repetition_penalty",
            "seed",
            "max_input_tokens",
            "image_max_edge",
            "max_image_tiles",
            "downsample_mode",
        )
        if any(getattr(config, name) != getattr(defaults, name) for name in cuda_only):
            raise ValueError(
                "CUDA-only settings require a _cuda model ID; MLX wrappers use their original settings"
            )
        self.config = config
        self.wrapper = wrapper
        self.options_type = options_type
        self.vlm = None
        self.model_id = config.id

    def load(self) -> None:
        """Load this model once. Args: None. Returns: None."""
        self.vlm = self.wrapper()
        self.model_id = self.vlm.model_id

    def generate(self, prompt: PreparedPrompt) -> Iterator[str]:
        """Delegate generation with one decoded optional image.

        Args: prompt contains text and the run-local image path.
        Yields: Unmodified model text chunks. Image resources close on failure too.
        """
        options = self.options_type(
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            enable_thinking=self.config.enable_thinking,
            thinking_budget=self.config.thinking_budget,
        )
        if prompt.image is None:
            yield from self.vlm.generate(prompt.text, options=options)
            return
        with Image.open(prompt.image) as source:
            image = source.convert("RGB")
        try:
            yield from self.vlm.generate(prompt.text, images=[image], options=options)
        finally:
            image.close()

    def unload(self) -> None:
        """Release weights or clean cache after a failed constructor.

        Args: None. Returns: None.
        """
        if self.vlm is not None:
            self.vlm.unload()
            self.vlm = None
            return
        import gc
        import mlx.core as mx

        gc.collect()
        mx.clear_cache()


def qwen_session(config: ModelConfig) -> ModelSession:
    """Adapt Qwen lazily. Args: config defines generation. Returns: Unloaded session."""
    from models_old.qwen35_9B_mlx import QWEN_359B, GenerationOptions

    return MLXSession(config, QWEN_359B, GenerationOptions)


def gemma_session(config: ModelConfig) -> ModelSession:
    """Adapt Gemma lazily. Args: config defines generation. Returns: Unloaded session."""
    from models_old.gemma_12B_mlx import GEMMA_4_12B, GenerationOptions

    return MLXSession(config, GEMMA_4_12B, GenerationOptions)


def gguf_session(config: ModelConfig) -> ModelSession:
    """Adapt a pinned GGUF model lazily, without loading weights or a runtime."""
    from models_old.gguf_session import GGUFSession

    return GGUFSession(config)


def default_models() -> dict[str, Callable[[ModelConfig], ModelSession]]:
    """Declare available factories without importing GPU libraries or loading weights."""
    from models_old.cuda_catalog import CUDA_MODELS
    from models_old.gguf_catalog import GGUF_MODELS
    from .cuda import CUDASession

    return {
        "qwen35_9b": qwen_session,
        "gemma4_12b": gemma_session,
        **{model_id: CUDASession for model_id in CUDA_MODELS},
        **{model_id: gguf_session for model_id in GGUF_MODELS},
    }
