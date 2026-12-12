"""Pinned official checkpoints; importing this catalog never loads weights."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    """Identify a checkpoint, its configured loading policy and download footprint."""

    id: str
    family: str
    checkpoint: str
    revision: str
    quantization: str = "nf4"
    source_gb: float = 0.0
    optional: bool = False
    trust_remote_code: bool = False
    supports_thinking: bool = False


CUDA_MODELS = {
    "qwen35_08b_cuda": ModelSpec(
        "qwen35_08b_cuda", "qwen35",
        "Qwen/Qwen3.5-0.8B", "2fc06364715b967f1860aea9cf38778875588b17",
        quantization="int8", source_gb=1.747, optional=True,
        trust_remote_code=False, supports_thinking=True,
    ),
    "qwen35_2b_cuda": ModelSpec(
        "qwen35_2b_cuda", "qwen35",
        "Qwen/Qwen3.5-2B", "15852e8c16360a2fea060d615a32b45270f8a8fc",
        quantization="nf4", source_gb=4.548, optional=False,
        trust_remote_code=False, supports_thinking=True,
    ),
    "qwen35_4b_cuda": ModelSpec(
        "qwen35_4b_cuda", "qwen35",
        "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
        quantization="nf4", source_gb=9.320, optional=False,
        trust_remote_code=False, supports_thinking=True,
    ),
    "qwen35_9b_cuda": ModelSpec(
        "qwen35_9b_cuda", "qwen35",
        "Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a",
        quantization="nf4", source_gb=19.306, optional=False,
        trust_remote_code=False, supports_thinking=True,
    ),
    "gemma4_e2b_cuda": ModelSpec(
        "gemma4_e2b_cuda", "gemma4",
        "google/gemma-4-E2B-it", "4adf15748de9e1a0097b6274cee9c15836c41c37",
        quantization="nf4", source_gb=10.247, optional=False,
        trust_remote_code=False, supports_thinking=True,
    ),
    "gemma4_e4b_cuda": ModelSpec(
        "gemma4_e4b_cuda", "gemma4",
        "google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c",
        quantization="nf4", source_gb=15.993, optional=False,
        trust_remote_code=False, supports_thinking=True,
    ),
    "gemma4_12b_cuda": ModelSpec(
        "gemma4_12b_cuda", "gemma4",
        "google/gemma-4-12B-it", "43c9d014b231474fa7212dbb48a762566c2b255d",
        quantization="nf4", source_gb=23.920, optional=False,
        trust_remote_code=False, supports_thinking=True,
    ),
    "ministral3_3b_cuda": ModelSpec(
        "ministral3_3b_cuda", "ministral3",
        "mistralai/Ministral-3-3B-Instruct-2512-BF16", "ef287ce8b4b5f858eaf679e9d6402265beb8624f",
        quantization="nf4", source_gb=7.698, optional=False,
        trust_remote_code=False, supports_thinking=False,
    ),
    "ministral3_8b_cuda": ModelSpec(
        "ministral3_8b_cuda", "ministral3",
        "mistralai/Ministral-3-8B-Instruct-2512-BF16", "fb3313d27dd71163eb24636a1845883489b542f2",
        quantization="nf4", source_gb=17.836, optional=False,
        trust_remote_code=False, supports_thinking=False,
    ),
    "ministral3_14b_cuda": ModelSpec(
        "ministral3_14b_cuda", "ministral3",
        "mistralai/Ministral-3-14B-Instruct-2512-BF16", "e4cc03482199411cf0051723b3303e2c6a93c8b6",
        quantization="nf4", source_gb=27.890, optional=True,
        trust_remote_code=False, supports_thinking=False,
    ),
    "internvl35_2b_cuda": ModelSpec(
        "internvl35_2b_cuda", "internvl35",
        "OpenGVLab/InternVL3_5-2B-HF", "3f301ffcf3dcbb47893afae6650ea3e78d96fb6d",
        quantization="nf4", source_gb=4.697, optional=False,
        trust_remote_code=False, supports_thinking=False,
    ),
    "internvl35_4b_cuda": ModelSpec(
        "internvl35_4b_cuda", "internvl35",
        "OpenGVLab/InternVL3_5-4B-HF", "6bd4487402110ef9889ba50eb7aefeb302526fed",
        quantization="nf4", source_gb=9.465, optional=False,
        trust_remote_code=False, supports_thinking=False,
    ),
    "internvl35_8b_cuda": ModelSpec(
        "internvl35_8b_cuda", "internvl35",
        "OpenGVLab/InternVL3_5-8B-HF", "741a7d03020411e666c6109218ab71e08151ef86",
        quantization="nf4", source_gb=17.057, optional=False,
        trust_remote_code=False, supports_thinking=False,
    ),
    "llava_onevision_7b_cuda": ModelSpec(
        "llava_onevision_7b_cuda", "llava_onevision",
        "llava-hf/llava-onevision-qwen2-7b-ov-hf", "0d50680527681998e456c7b78950205bedd8a068",
        quantization="nf4", source_gb=16.062, optional=False,
        trust_remote_code=False, supports_thinking=False,
    ),
    "minicpm_v26_cuda": ModelSpec(
        "minicpm_v26_cuda", "minicpm_v26",
        "openbmb/MiniCPM-V-2_6", "6c04d9e3022bcff6e6738dfb1fc19a5cfd2a855f",
        quantization="nf4", source_gb=16.198, optional=False,
        trust_remote_code=True, supports_thinking=False,
    ),
    "minicpm_v46_cuda": ModelSpec(
        "minicpm_v46_cuda", "minicpm_v46",
        "openbmb/MiniCPM-V-4.6", "97328f3c2d70c4645b6a35594807eb6932068635",
        quantization="none", source_gb=2.601, optional=False,
        trust_remote_code=False, supports_thinking=True,
    ),
}

