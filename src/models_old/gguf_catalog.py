"""Pinned GGUF artifacts and explicit profiles for the additional model runner.

Importing this module performs no downloads or model/runtime imports.
"""

from dataclasses import dataclass
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def weights_root() -> Path:
    """Return the dedicated artifact directory, optionally selected with GGUF_ROOT."""
    return Path(os.environ.get("GGUF_ROOT", ROOT / "runs/large_models/weights")).expanduser().resolve()


@dataclass(frozen=True)
class Artifact:
    """One exact Hub file with its published byte count and SHA-256."""

    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class GGUFModelSpec:
    """Identify a pinned model, its artifacts and explicit runtime placement."""

    id: str
    repo_id: str
    revision: str
    files: tuple[Artifact, ...]
    model_file: str
    projector_file: str | None
    quantization: str
    extra_args: tuple[str, ...] = ()
    final_response_prefix: str = ""

    @property
    def directory(self) -> Path:
        """Keep revisions separate so a new download never replaces old weights."""
        return weights_root() / self.id / self.revision

    @property
    def supports_images(self) -> bool:
        """Report image capability from the explicitly selected projector."""
        return self.projector_file is not None


GGUF_MODELS = {
    'qwen38_27b_gguf': GGUFModelSpec(
        id='qwen38_27b_gguf',
        repo_id='unsloth/Qwen3.8-27B-GGUF',
        revision='4af51b3542f775b0a8e4b310bfb3f17e01c306c9',
        files=(
            Artifact('Qwen3.8-27B-UD-IQ4_XS.gguf', 14352911264,
                     '4b194b34ecec99fdfb74caef84445ccd01c987de87d96ae8ca50dc434b4b0a38'),
            Artifact('mmproj-BF16.gguf', 931146432,
                     '83ee4f4f205fa514161778c41df1ea14144faa0f713510893b63c2395f5c2d53'),
        ),
        model_file='Qwen3.8-27B-UD-IQ4_XS.gguf',
        projector_file='mmproj-BF16.gguf',
        quantization='UD-IQ4_XS',
        extra_args=(),
    ),
    'muse_glimmer30b_gguf': GGUFModelSpec(
        id='muse_glimmer30b_gguf',
        repo_id='unsloth/Muse-Glimmer-30B-GGUF',
        revision='faa5b025c584459c13febfa5c59883516710ae39',
        files=(
            Artifact('Muse-Glimmer-30B-UD-Q4_K_XL.gguf', 15878222368,
                     '82bece304887a313ece08400bc030f6066c7bff5b906b0cd40308ec8a409fd38'),
            Artifact('mmproj-kquant.gguf', 1400328928,
                     'f48b452316f9b213758e8659444029b961a24a07f99a1abb2a9f88b06f7c00c6'),
        ),
        model_file='Muse-Glimmer-30B-UD-Q4_K_XL.gguf',
        projector_file='mmproj-kquant.gguf',
        quantization='UD-Q4_K_XL',
        extra_args=('--no-mmproj-offload',),
        final_response_prefix=' to=user<|message|>',
    ),
    'gemma4_26ba4b_gguf': GGUFModelSpec(
        id='gemma4_26ba4b_gguf',
        repo_id='google/gemma-4-26B-A4B-it-qat-q4_0-gguf',
        revision='d1c082be9cf3c8a514acf63b8761f4b41935842e',
        files=(
            Artifact('gemma-4-26B-it-mmproj.gguf', 1194828160,
                     'a359953a076b877db30c31dbbb4c6d93b4a6e017ee5db5784247e4d4c0dd4f3b'),
            Artifact('gemma-4-26B_q4_0-it.gguf', 14439363584,
                     '3eca3b8f6d7baf218a7dd6bba5fb59a56ee25fe2d567b6f5f589b4f697eca51d'),
        ),
        model_file='gemma-4-26B_q4_0-it.gguf',
        projector_file='gemma-4-26B-it-mmproj.gguf',
        quantization='QAT-Q4_0',
        extra_args=(),
    ),
    'gpt_oss20b_gguf': GGUFModelSpec(
        id='gpt_oss20b_gguf',
        repo_id='ggml-org/gpt-oss-20b-GGUF',
        revision='41e8a94d15d62070b36cf4553a0250717ecf46b8',
        files=(
            Artifact('gpt-oss-20b-MXFP4.gguf', 12109566624,
                     '27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901'),
        ),
        model_file='gpt-oss-20b-MXFP4.gguf',
        projector_file=None,
        quantization='MXFP4',
        extra_args=(),
        final_response_prefix='<|channel|>final<|message|>',
    ),
    'mistral_small32_24b_gguf': GGUFModelSpec(
        id='mistral_small32_24b_gguf',
        repo_id='bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF',
        revision='b3592d09be469bedab6be51f577824b3b6b76ba1',
        files=(
            Artifact('mistralai_Mistral-Small-3.2-24B-Instruct-2506-Q4_K_S.gguf', 13549285504,
                     '5701cb61525b7ae9a2ba983719707a383d59a390ec11fe13b8cd94b6f85b8461'),
            Artifact('mmproj-mistralai_Mistral-Small-3.2-24B-Instruct-2506-bf16.gguf', 887647040,
                     'b9ff6c74328e5221a2d6d6aca41be6c203b2eaab66bdba2ba481afdf4240fb3c'),
        ),
        model_file='mistralai_Mistral-Small-3.2-24B-Instruct-2506-Q4_K_S.gguf',
        projector_file='mmproj-mistralai_Mistral-Small-3.2-24B-Instruct-2506-bf16.gguf',
        quantization='Q4_K_S',
        extra_args=(),
    ),
    'qwen4_35ba3b_gguf': GGUFModelSpec(
        id='qwen4_35ba3b_gguf',
        repo_id='unsloth/Qwen4-35B-A3B-GGUF',
        revision='3260a77d6f04ad2a5b227b1915b6a1d148140fad',
        files=(
            Artifact('UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf', 20516282464,
                     '9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832'),
            Artifact('UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf', 11520258240,
                     '419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4'),
            Artifact('mmproj-BF16.gguf', 902822144,
                     'db3ccef727493272bd338ca87a3e186caaf5fe442118de1c561f7e07ac15a70e'),
        ),
        model_file='UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf',
        projector_file='mmproj-BF16.gguf',
        quantization='UD-IQ4_XS',
        # Input embeddings already use CPU in this runtime. A manual tensor
        # override disables its automatic fitting of the remaining MoE weights.
        extra_args=('--no-mmproj-offload',),
    ),
}
