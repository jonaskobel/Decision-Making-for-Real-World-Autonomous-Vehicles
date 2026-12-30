"""Run a local Qwen vision-language checkpoint on one CUDA device."""

import gc
from time import perf_counter

from ..types import GenerationConfig, ModelRequest, ModelResult
from .catalog import TransformersModel
from .config import TransformersConfig


class TransformersSession:
    """Own the processor and model for a sequence of requests."""

    def __init__(self, spec: TransformersModel):
        """Keep the checkpoint and loading settings without importing Torch."""
        self.spec = spec
        self.config = TransformersConfig()
        self.processor = None
        self.model = None

    def load(self) -> None:
        """Load the pinned processor and NF4 weights from the local Hub cache."""
        if self.model is not None:
            raise RuntimeError("Model is already loaded")

        import torch

        if not torch.cuda.is_available():
            raise RuntimeError(f"{self.spec.id} requires a CUDA device")

        from transformers import (
            AutoModelForImageTextToText,
            AutoProcessor,
            BitsAndBytesConfig,
        )

        dtype = getattr(torch, self.config.dtype)
        quantization = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type=self.config.quantization,
            bnb_4bit_compute_dtype=dtype,
            bnb_4bit_use_double_quant=True,
            llm_int8_skip_modules=["visual", "lm_head"],
        )
        self.processor = AutoProcessor.from_pretrained(
            self.spec.checkpoint, revision=self.spec.revision, local_files_only=True
        )
        self.model = AutoModelForImageTextToText.from_pretrained(
            self.spec.checkpoint,
            revision=self.spec.revision,
            local_files_only=True,
            device_map={"": self.config.device},
            dtype=dtype,
            attn_implementation=self.config.attention,
            quantization_config=quantization,
        )
        self.model.eval()

    def generate(self, request: ModelRequest, config: GenerationConfig) -> ModelResult:
        """Generate one answer and count only the tokens after the prompt."""
        if self.model is None:
            raise RuntimeError("Load the model before generating")

        import torch

        start = perf_counter()
        inputs = self.processor.apply_chat_template(
            request.messages(),
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=False,
            return_dict=True,
            return_tensors="pt",
        ).to(device=self.model.device, dtype=self.model.dtype)
        input_tokens = inputs["input_ids"].shape[-1]

        sampling = {"do_sample": config.temperature > 0}
        if config.temperature > 0:
            sampling.update(
                temperature=config.temperature, top_p=config.top_p, top_k=config.top_k
            )

        with torch.inference_mode(), torch.random.fork_rng():
            torch.manual_seed(config.seed)
            output = self.model.generate(
                **inputs, max_new_tokens=config.max_tokens, **sampling
            )

        answer = output[0, input_tokens:].tolist()
        text = self.processor.decode(answer, skip_special_tokens=True)
        return ModelResult(
            self.spec.id, text, perf_counter() - start, input_tokens, len(answer)
        )

    def unload(self) -> None:
        """Release model references and return unused CUDA memory to the driver."""
        self.processor = None
        if self.model is None:
            return

        import torch

        self.model = None
        gc.collect()
        with torch.cuda.device(self.config.device):
            torch.cuda.empty_cache()
