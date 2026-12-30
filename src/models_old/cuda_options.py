"""Lightweight, validated options shared by direct CUDA family wrappers."""

from dataclasses import dataclass
import math
import re


def _number(name: str, value: object, minimum: float, maximum: float | None = None) -> None:
    """Require a finite numeric value in the specified inclusive interval."""
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < minimum
            or (maximum is not None and value > maximum)):
        raise ValueError(f"Invalid {name}: {value!r}")


@dataclass(frozen=True, slots=True, kw_only=True)
class ModelLoadOptions:
    """Select precision, CUDA placement and local snapshot loading.

    `none` uses the requested dtype; NF4/int8 quantize eligible language linear
    layers. Vision encoders, projectors and output heads remain unquantized.
    """

    quantization: str = "nf4"
    dtype: str = "bfloat16"
    device: str = "cuda:0"
    attn_implementation: str = "sdpa"
    local_files_only: bool = True
    cache_dir: str | None = None
    revision: str = "main"
    trust_remote_code: bool = False
    bnb_double_quant: bool = True

    def __post_init__(self) -> None:
        """Reject unsupported precision, placement and download settings."""
        if self.quantization not in {"nf4", "int8", "none"}:
            raise ValueError("quantization must be nf4, int8 or none")
        if self.dtype not in {"bfloat16", "float16", "float32"}:
            raise ValueError("dtype must be bfloat16, float16 or float32")
        if not isinstance(self.device, str) or not re.fullmatch(r"cuda(?::[0-9]+)?", self.device):
            raise ValueError("device must be cuda or cuda:<index>; CPU offloading is not enabled")
        if self.attn_implementation not in {"sdpa", "eager", "flash_attention_2"}:
            raise ValueError("Unsupported attn_implementation")
        for name in ("local_files_only", "trust_remote_code", "bnb_double_quant"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be a boolean")
        for name in ("revision", "cache_dir"):
            value = getattr(self, name)
            if (value is None and name == "revision") or (value is not None and
                    (not isinstance(value, str) or not value.strip())):
                raise ValueError(f"{name} must be a nonempty string")


@dataclass(frozen=True, slots=True, kw_only=True)
class GenerationOptions:
    """Control batch-one generation and explicitly bounded image processing.

    Temperature zero selects greedy decoding. max_input_tokens rejects oversized
    expanded prompts instead of truncating them. Seed resets each request's RNG.
    """

    max_tokens: int = 2000
    temperature: float = 0.2
    enable_thinking: bool = False
    thinking_budget: int | None = None
    top_p: float = 0.95
    top_k: int = 20
    repetition_penalty: float = 1.0
    seed: int = 42
    max_input_tokens: int = 8192
    image_max_edge: int = 1024
    max_image_tiles: int = 4
    downsample_mode: str = "16x"

    def __post_init__(self) -> None:
        """Validate values without importing a GPU runtime or accessing the Hub."""
        for name in ("max_tokens", "max_input_tokens", "image_max_edge", "max_image_tiles"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        for name in ("top_k", "seed"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer")
        _number("temperature", self.temperature, 0)
        _number("top_p", self.top_p, 0, 1)
        _number("repetition_penalty", self.repetition_penalty, 0)
        if self.top_p == 0 or self.repetition_penalty == 0:
            raise ValueError("top_p and repetition_penalty must be positive")
        if type(self.enable_thinking) is not bool:
            raise ValueError("enable_thinking must be a boolean")
        if self.thinking_budget is not None:
            if (type(self.thinking_budget) is not int or self.thinking_budget <= 0
                    or self.thinking_budget > self.max_tokens or not self.enable_thinking):
                raise ValueError("thinking_budget requires thinking and must be within max_tokens")
        if self.downsample_mode not in {"4x", "16x"}:
            raise ValueError("downsample_mode must be 4x or 16x")

    def to_transformers_kwargs(self) -> dict:
        """Map generation controls, omitting sampling-only options for greedy runs."""
        result = {"max_new_tokens": self.max_tokens, "do_sample": self.temperature > 0,
                  "repetition_penalty": self.repetition_penalty, "use_cache": True}
        if self.temperature > 0:
            result.update(temperature=self.temperature, top_p=self.top_p, top_k=self.top_k)
        return result
