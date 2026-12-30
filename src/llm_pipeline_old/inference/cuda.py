"""Adapt direct CUDA wrappers to the existing prepared-prompt session contract."""

from dataclasses import asdict
from importlib import import_module
import json

from PIL import Image

from models_old.cuda_catalog import CUDA_MODELS
from models_old.cuda_options import GenerationOptions, ModelLoadOptions

FAMILY_WRAPPERS = {
    "qwen35": ("models.qwen35_cuda", "Qwen35CUDA"),
    "gemma4": ("models.gemma4_cuda", "Gemma4CUDA"),
    "ministral3": ("models.ministral3_cuda", "Ministral3CUDA"),
    "internvl35": ("models.internvl35_cuda", "InternVL35CUDA"),
    "llava_onevision": ("models.llava_onevision_cuda", "LLaVAOneVisionCUDA"),
    "minicpm_v26": ("models.minicpm_v_cuda", "MiniCPMVCUDA"),
    "minicpm_v46": ("models.minicpm_v_cuda", "MiniCPMVCUDA"),
}


def request_arguments(prompt) -> tuple[str, dict]:
    """Separate saved system instructions and select supported finite JSON outputs.

    Args: prompt contains the exact rendered text, source system text and schema.
    Returns: User text and optional CUDA generate keyword arguments. Only a
        matching leading system resource is removed; scene text is preserved.
    """
    text = prompt.text
    kwargs = {}
    system = prompt.provenance.get("system_text")
    if isinstance(system, str) and system.strip():
        kwargs["system_prompt"] = system.strip()
        for prefix in ("SYSTEM\n" + system.strip(), system):
            if text.startswith(prefix) and (
                len(text) == len(prefix) or text[len(prefix)] == "\n"
            ):
                text = text[len(prefix) :].lstrip("\n")
                break

    schema = prompt.response_schema
    properties = schema.get("properties", {})
    action = properties.get("action", {})
    codes = action.get("enum")
    if (
        schema.get("type") == "object"
        and set(properties) == {"action"}
        and schema.get("required") == ["action"]
        and schema.get("additionalProperties") is False
        and action.get("type") == "string"
        and isinstance(codes, list)
        and codes
        and all(isinstance(code, str) and code for code in codes)
    ):
        kwargs["allowed_responses"] = tuple(
            json.dumps({"action": code}, ensure_ascii=False, separators=(",", ":"))
            for code in codes
        )
    return text, kwargs


class CUDASession:
    """Own one explicitly configured checkpoint; construction never loads it."""

    def __init__(self, config):
        """Resolve a stable CUDA ID and validate options before touching weights."""
        self.config = config
        self.spec = CUDA_MODELS[config.id]
        if (
            config.checkpoint
            and config.checkpoint != self.spec.checkpoint
            and not config.revision
        ):
            raise ValueError("A checkpoint override requires its own explicit revision")
        self.checkpoint = config.checkpoint or self.spec.checkpoint
        self.options = GenerationOptions(**config.generation_settings())
        self.load_options = ModelLoadOptions(**config.load_settings(self.spec))
        module_name, class_name = FAMILY_WRAPPERS[self.spec.family]
        wrapper = getattr(import_module(module_name), class_name)
        kwargs = (
            {"variant": self.spec.family}
            if self.spec.family.startswith("minicpm_v")
            else {}
        )
        self.vlm = wrapper(
            self.checkpoint, load_options=self.load_options, autoload=False, **kwargs
        )
        self.vlm._validate_options(self.options)
        self.model_id = self.checkpoint

    def load(self) -> None:
        """Load the selected checkpoint once for all prepared samples."""
        self.vlm.load()

    def generate(self, prompt):
        """Forward frozen scene evidence with real roles and schema-bound decoding."""
        self.vlm.last_metrics = {}
        text, kwargs = request_arguments(prompt)
        if prompt.image is None:
            yield from self.vlm.generate(text, options=self.options, **kwargs)
            return
        with Image.open(prompt.image) as source:
            image = source.convert("RGB")
        try:
            yield from self.vlm.generate(
                text, images=[image], options=self.options, **kwargs
            )
        finally:
            image.close()

    @property
    def metadata(self) -> dict:
        """Expose resolved loading policy and the latest actual request metrics."""
        return {
            "backend": "transformers_cuda",
            "experiment_model_id": self.config.id,
            "load": self.vlm.load_metadata,
            "request": self.vlm.last_metrics,
            "effective_load_options": asdict(self.load_options),
        }

    def unload(self) -> None:
        """Release the checkpoint and its selected CUDA allocator cache."""
        self.vlm.unload()
