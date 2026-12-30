"""Pinned Transformers checkpoints available for session selection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TransformersModel:
    """A model ID and its exact Hugging Face checkpoint."""

    id: str
    checkpoint: str
    revision: str


MODELS = {
    "qwen35_08b_cuda": TransformersModel(
        id="qwen35_08b_cuda",
        checkpoint="Qwen/Qwen3.5-0.8B",
        revision="2fc06364715b967f1860aea9cf38778875588b17",
    ),
    "qwen35_2b_cuda": TransformersModel(
        id="qwen35_2b_cuda",
        checkpoint="Qwen/Qwen3.5-2B",
        revision="15852e8c16360a2fea060d615a32b45270f8a8fc",
    ),
    "qwen35_4b_cuda": TransformersModel(
        id="qwen35_4b_cuda",
        checkpoint="Qwen/Qwen3.5-4B",
        revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
    ),
    "qwen35_9b_cuda": TransformersModel(
        id="qwen35_9b_cuda",
        checkpoint="Qwen/Qwen3.5-9B",
        revision="c202236235762e1c871ad0ccb60c8ee5ba337b9a",
    ),
    "gemma4_e2b_cuda": TransformersModel(
        id="gemma4_e2b_cuda",
        checkpoint="google/gemma-4-E2B-it",
        revision="4adf15748de9e1a0097b6274cee9c15836c41c37",
    ),
    "gemma4_e4b_cuda": TransformersModel(
        id="gemma4_e4b_cuda",
        checkpoint="google/gemma-4-E4B-it",
        revision="4ecc2ba63bcac23ba4a767fc87025b1450f84c9c",
    ),
    "gemma4_12b_cuda": TransformersModel(
        id="gemma4_12b_cuda",
        checkpoint="google/gemma-4-12B-it",
        revision="43c9d014b231474fa7212dbb48a762566c2b255d",
    ),
    "ministral3_3b_cuda": TransformersModel(
        id="ministral3_3b_cuda",
        checkpoint="mistralai/Ministral-3-3B-Instruct-2512-BF16",
        revision="ef287ce8b4b5f858eaf679e9d6402265beb8624f",
    ),
    "ministral3_8b_cuda": TransformersModel(
        id="ministral3_8b_cuda",
        checkpoint="mistralai/Ministral-3-8B-Instruct-2512-BF16",
        revision="fb3313d27dd71163eb24636a1845883489b542f2",
    ),
    "ministral3_14b_cuda": TransformersModel(
        id="ministral3_14b_cuda",
        checkpoint="mistralai/Ministral-3-14B-Instruct-2512-BF16",
        revision="e4cc03482199411cf0051723b3303e2c6a93c8b6",
    ),
    "internvl35_2b_cuda": TransformersModel(
        id="internvl35_2b_cuda",
        checkpoint="OpenGVLab/InternVL3_5-2B-HF",
        revision="3f301ffcf3dcbb47893afae6650ea3e78d96fb6d",
    ),
    "internvl35_4b_cuda": TransformersModel(
        id="internvl35_4b_cuda",
        checkpoint="OpenGVLab/InternVL3_5-4B-HF",
        revision="6bd4487402110ef9889ba50eb7aefeb302526fed",
    ),
    "internvl35_8b_cuda": TransformersModel(
        id="internvl35_8b_cuda",
        checkpoint="OpenGVLab/InternVL3_5-8B-HF",
        revision="741a7d03020411e666c6109218ab71e08151ef86",
    ),
    "llava_onevision_7b_cuda": TransformersModel(
        id="llava_onevision_7b_cuda",
        checkpoint="llava-hf/llava-onevision-qwen2-7b-ov-hf",
        revision="0d50680527681998e456c7b78950205bedd8a068",
    ),
    "minicpm_v26_cuda": TransformersModel(
        id="minicpm_v26_cuda",
        checkpoint="openbmb/MiniCPM-V-2_6",
        revision="6c04d9e3022bcff6e6738dfb1fc19a5cfd2a855f",
    ),
    "minicpm_v46_cuda": TransformersModel(
        id="minicpm_v46_cuda",
        checkpoint="openbmb/MiniCPM-V-4.6",
        revision="97328f3c2d70c4645b6a35594807eb6932068635",
    ),
}
