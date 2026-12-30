"""Loading settings for the local Transformers checkpoint."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TransformersConfig:
    """Select the CUDA device, weights and attention implementation."""

    device: str = "cuda:0"
    dtype: str = "bfloat16"
    quantization: str = "nf4"
    attention: str = "sdpa"
