"""Explicit factories adapting the existing Qwen and Gemma model wrappers."""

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
    from models.qwen35_9B_mlx import QWEN_359B, GenerationOptions

    return MLXSession(config, QWEN_359B, GenerationOptions)


def gemma_session(config: ModelConfig) -> ModelSession:
    """Adapt Gemma lazily. Args: config defines generation. Returns: Unloaded session."""
    from models.gemma_12B_mlx import GEMMA_4_12B, GenerationOptions

    return MLXSession(config, GEMMA_4_12B, GenerationOptions)


def default_models() -> dict[str, Callable[[ModelConfig], ModelSession]]:
    """Declare available factories. Args: None. Returns: Registry without importing MLX."""
    return {"qwen35_9b": qwen_session, "gemma4_12b": gemma_session}
