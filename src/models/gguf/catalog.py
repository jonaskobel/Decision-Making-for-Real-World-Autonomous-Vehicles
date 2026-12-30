"""Pinned GGUF files available for session selection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GGUFModel:
    """A model ID and its weight file and optional vision projector."""

    id: str
    checkpoint: str
    revision: str
    model_file: str
    projector_file: str | None


MODELS = {
    "qwen38_27b_gguf": GGUFModel(
        id="qwen38_27b_gguf",
        checkpoint="unsloth/Qwen3.8-27B-GGUF",
        revision="4af51b3542f775b0a8e4b310bfb3f17e01c306c9",
        model_file="Qwen3.8-27B-UD-IQ4_XS.gguf",
        projector_file="mmproj-BF16.gguf",
    ),
    "muse_glimmer30b_gguf": GGUFModel(
        id="muse_glimmer30b_gguf",
        checkpoint="unsloth/Muse-Glimmer-30B-GGUF",
        revision="faa5b025c584459c13febfa5c59883516710ae39",
        model_file="Muse-Glimmer-30B-UD-Q4_K_XL.gguf",
        projector_file="mmproj-kquant.gguf",
    ),
    "gemma4_26ba4b_gguf": GGUFModel(
        id="gemma4_26ba4b_gguf",
        checkpoint="google/gemma-4-26B-A4B-it-qat-q4_0-gguf",
        revision="d1c082be9cf3c8a514acf63b8761f4b41935842e",
        model_file="gemma-4-26B_q4_0-it.gguf",
        projector_file="gemma-4-26B-it-mmproj.gguf",
    ),
    "gpt_oss20b_gguf": GGUFModel(
        id="gpt_oss20b_gguf",
        checkpoint="ggml-org/gpt-oss-20b-GGUF",
        revision="41e8a94d15d62070b36cf4553a0250717ecf46b8",
        model_file="gpt-oss-20b-MXFP4.gguf",
        projector_file=None,
    ),
    "mistral_small32_24b_gguf": GGUFModel(
        id="mistral_small32_24b_gguf",
        checkpoint="bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF",
        revision="b3592d09be469bedab6be51f577824b3b6b76ba1",
        model_file="mistralai_Mistral-Small-3.2-24B-Instruct-2506-Q4_K_S.gguf",
        projector_file="mmproj-mistralai_Mistral-Small-3.2-24B-Instruct-2506-bf16.gguf",
    ),
    "qwen4_35ba3b_gguf": GGUFModel(
        id="qwen4_35ba3b_gguf",
        checkpoint="unsloth/Qwen4-35B-A3B-GGUF",
        revision="3260a77d6f04ad2a5b227b1915b6a1d148140fad",
        model_file="UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf",
        projector_file="mmproj-BF16.gguf",
    ),
}
