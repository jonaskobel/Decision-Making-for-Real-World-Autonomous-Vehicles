"""Direct CUDA model lifecycle shared by the family wrappers.

Imports and autoload=False constructors are offline and lightweight. Generation
is buffered and yields the completed answer through the same iterator interface
as the MLX wrappers; it does not start background generation threads.
"""

from collections.abc import Iterator, Sequence
from dataclasses import asdict
import gc
from pathlib import Path
from time import perf_counter

from PIL import Image

from .cuda_catalog import CUDA_MODELS
from .cuda_options import GenerationOptions, ModelLoadOptions
from .generation_constraints import ResponseConstraint


# bitsandbytes applies these exclusions to eligible linear modules. Actual
# quantized module names are recorded after load; embeddings are not linear.
QUANTIZATION_EXCLUSIONS = (
    "lm_head", "vision_tower", "vision_model", "visual", "multi_modal_projector",
    "multimodal_projector", "mlp1", "resampler", "vpm", "audio_tower",
    "audio_model", "embed_vision", "embed_audio",
)
DOWNLOAD_PATTERNS = ("*.json", "*.jinja", "*.txt", "*.model", "*.tiktoken",
                     "*.py", "*.safetensors", "LICENSE*", "README.md")
DOWNLOAD_EXCLUSIONS = ("consolidated*.safetensors", "original/*")


class CUDAVLM:
    """Load one family checkpoint and generate from a prompt and PIL images.

    Subclasses declare family, default_checkpoint and supported native types.
    Callers can supply load_options and choose autoload=False for explicit loading.
    """

    family = ""
    default_checkpoint = ""
    model_types: tuple[str, ...] = ()
    supports_thinking = False
    assistant_prefill = ""

    def __init__(self, checkpoint: str | None = None, *,
                 load_options: ModelLoadOptions | None = None,
                 logger=None, autoload: bool = True):
        """Store settings, optionally loading weights immediately like MLX."""
        self._model_id = checkpoint or self.default_checkpoint
        spec = next((s for s in CUDA_MODELS.values() if s.checkpoint == self._model_id), None)
        self.load_options = load_options or ModelLoadOptions(
            quantization=spec.quantization if spec else "nf4",
            revision=spec.revision if spec else "main",
            trust_remote_code=spec.trust_remote_code if spec else False,
        )
        self._logger = logger
        self._model = None
        self._processor = None
        self._snapshot = None
        self.last_metrics: dict = {}
        self.load_metadata: dict = {}
        if autoload:
            self.load()

    @property
    def model_id(self) -> str:
        """Return the exact Hugging Face repository or local checkpoint path."""
        return self._model_id

    @property
    def model(self):
        """Return the loaded model, or None before loading/after unloading."""
        return self._model

    @property
    def processor(self):
        """Return the loaded processor (tokenizer for legacy MiniCPM)."""
        return self._processor

    @property
    def active_memory_gib(self) -> float:
        """Return allocator usage on the selected CUDA device in GiB."""
        if self._model is None:
            return 0.0
        import torch
        return torch.cuda.memory_allocated(self.load_options.device) / 1024**3

    def _log(self, message: str) -> None:
        """Forward lifecycle messages to an optional existing project logger."""
        if self._logger is not None:
            self._logger.info(message)

    def _resolve_snapshot(self) -> str:
        """Resolve local files by default; missing weights never trigger a pull."""
        path = Path(self.model_id).expanduser()
        if path.is_dir():
            return str(path.resolve())
        from huggingface_hub import snapshot_download
        try:
            return snapshot_download(
                self.model_id, revision=self.load_options.revision,
                cache_dir=self.load_options.cache_dir,
                local_files_only=self.load_options.local_files_only,
                allow_patterns=list(DOWNLOAD_PATTERNS),
                ignore_patterns=list(DOWNLOAD_EXCLUSIONS),
            )
        except Exception as error:
            raise RuntimeError(
                f"Cannot resolve {self.model_id}@{self.load_options.revision}. "
                "Download it explicitly first: python -m models.download_models "
                "--config experiments/configs/baseline_rtx5080.yaml --execute. "
                f"Original error: {error}"
            ) from error

    def _quantization_config(self):
        """Construct the requested BNB policy without changing checkpoint files."""
        if self.load_options.quantization == "none":
            return None
        import torch
        from transformers import BitsAndBytesConfig
        kwargs = {"llm_int8_skip_modules": list(QUANTIZATION_EXCLUSIONS)}
        if self.load_options.quantization == "int8":
            return BitsAndBytesConfig(load_in_8bit=True, **kwargs)
        return BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=getattr(torch, self.load_options.dtype),
            bnb_4bit_use_double_quant=self.load_options.bnb_double_quant, **kwargs,
        )

    def _attention_implementation(self, config) -> str | dict[str, str]:
        """Resolve attention backends for the checkpoint's modality components."""
        return self.load_options.attn_implementation

    def _load_components(self, snapshot: str, kwargs: dict):
        """Load a native Transformers processor and matching multimodal model."""
        from transformers import AutoConfig, AutoModelForImageTextToText, AutoProcessor
        config = AutoConfig.from_pretrained(snapshot, local_files_only=True,
                                            trust_remote_code=self.load_options.trust_remote_code)
        if config.model_type not in self.model_types:
            raise ValueError(f"{type(self).__name__} does not support model_type={config.model_type}")
        if getattr(config, "quantization_config", None):
            raise ValueError("Use an unquantized source checkpoint; its existing quantization conflicts with this policy")
        processor = AutoProcessor.from_pretrained(
            snapshot, local_files_only=True, trust_remote_code=self.load_options.trust_remote_code)
        self._processor = processor
        model_kwargs = dict(kwargs, attn_implementation=self._attention_implementation(config))
        model = AutoModelForImageTextToText.from_pretrained(snapshot, **model_kwargs)
        return model, processor

    def load(self) -> None:
        """Load once onto a single CUDA device, cleaning up partial failures."""
        if self._model is not None:
            return
        import torch
        import transformers
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable; activate decision-making-rtx5080 and check the NVIDIA driver")
        device = torch.device(self.load_options.device)
        torch.cuda.get_device_properties(device)
        snapshot = self._resolve_snapshot()
        kwargs = {
            "local_files_only": True,
            "trust_remote_code": self.load_options.trust_remote_code,
            "dtype": getattr(torch, self.load_options.dtype),
            "device_map": {"": str(device)},
            "attn_implementation": self.load_options.attn_implementation,
        }
        quantization = self._quantization_config()
        if quantization is not None:
            kwargs["quantization_config"] = quantization
        try:
            self._model, self._processor = self._load_components(snapshot, kwargs)
            self._model.eval()
            placements = getattr(self._model, "hf_device_map", {})
            if any(str(v) in {"cpu", "disk"} for v in placements.values()):
                raise RuntimeError("CPU/disk offloading is not permitted in this CUDA experiment")
            self._snapshot = snapshot
            quantized = [name for name, module in self._model.named_modules()
                         if type(module).__name__ in {"Linear4bit", "Linear8bitLt"}]
            self.load_metadata = {
                "checkpoint": self.model_id,
                "requested_revision": self.load_options.revision,
                "resolved_revision": Path(snapshot).name if Path(snapshot).parent.name == "snapshots" else None,
                "torch_version": torch.__version__, "transformers_version": transformers.__version__,
                "cuda_version": torch.version.cuda, "gpu": torch.cuda.get_device_name(device),
                "load_options": asdict(self.load_options),
                "effective_attn_implementation": self._attention_implementation(self._model.config),
                "quantization_exclusions": list(QUANTIZATION_EXCLUSIONS),
                "quantized_modules": quantized,
            }
            torch.cuda.synchronize(device)
            self._log(f"Loaded {self.model_id}: {self.active_memory_gib:.2f} GiB allocated")
        except Exception:
            # Keep the original loading error if a failed CUDA context also
            # makes synchronization/cache cleanup fail.
            try:
                self.unload()
            except Exception:
                self._model = None
                self._processor = None
                self._snapshot = None
            raise

    def _validate_options(self, options: GenerationOptions) -> None:
        """Reject controls that the chosen family cannot honor."""
        if options.thinking_budget is not None:
            raise ValueError("thinking_budget is not implemented by CUDA wrappers; use null and max_tokens")
        if options.enable_thinking and not self.supports_thinking:
            raise ValueError(f"Thinking is unsupported by {type(self).__name__}")
        if options.max_image_tiles != 4 and self.family not in {"internvl35", "minicpm_v46", "minicpm_v26"}:
            raise ValueError("max_image_tiles is only configurable for InternVL and MiniCPM")
        if options.downsample_mode != "16x" and self.family != "minicpm_v46":
            raise ValueError("downsample_mode is only configurable for MiniCPM-V 4.6")

    def _prepare_images(self, images: Sequence[Image.Image] | None,
                        options: GenerationOptions) -> list[Image.Image]:
        """Copy/convert images and apply the explicitly configured edge limit."""
        result = []
        try:
            for source in images or ():
                converted = source.convert("RGB")
                result.append(converted)
                converted.thumbnail((options.image_max_edge, options.image_max_edge), Image.Resampling.LANCZOS)
        except Exception:
            for item in result:
                item.close()
            raise
        return result

    def _processor_kwargs(self, options: GenerationOptions) -> dict:
        """Apply only the image options that have a supported family mapping."""
        kwargs = {"tokenize": True, "add_generation_prompt": True,
                  "return_dict": True, "return_tensors": "pt"}
        if self.supports_thinking:
            kwargs["enable_thinking"] = options.enable_thinking
        if self.family == "internvl35":
            kwargs["processor_kwargs"] = {"images_kwargs": {"max_patches": options.max_image_tiles}}
        if self.family == "minicpm_v46":
            kwargs["processor_kwargs"] = {"images_kwargs": {
                "max_slice_nums": options.max_image_tiles,
                "downsample_mode": options.downsample_mode}}
        return kwargs

    def _prepare_inputs(self, prompt: str, images: list[Image.Image],
                        options: GenerationOptions, *, system_prompt: str | None = None):
        """Apply the checkpoint template once and preserve integer tensor dtypes."""
        content = [{"type": "image", "image": image} for image in images]
        content.append({"type": "text", "text": prompt})
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": [{"type": "text", "text": system_prompt}]})
        messages.append({"role": "user", "content": content})
        kwargs = self._processor_kwargs(options)
        if self.assistant_prefill:
            template = self._processor.chat_template
            if not isinstance(template, str) or not template:
                raise ValueError("Assistant prefill requires the checkpoint's chat template")
            kwargs["chat_template"] = (
                template + "{% if add_generation_prompt %}"
                + self.assistant_prefill + "{% endif %}"
            )
        inputs = self._processor.apply_chat_template(
            messages, **kwargs)
        token_count = inputs["input_ids"].shape[-1]
        self._check_input_length(token_count, options)
        return self._move_inputs(inputs), token_count

    def _check_input_length(self, token_count: int, options: GenerationOptions) -> None:
        """Reject oversized expanded input or a request exceeding native context."""
        if token_count > options.max_input_tokens:
            raise ValueError(f"Expanded input has {token_count} tokens; max_input_tokens={options.max_input_tokens}; no truncation applied")
        text_config = getattr(self._model.config, "text_config", self._model.config)
        context_limit = getattr(text_config, "max_position_embeddings", None)
        if context_limit is not None and token_count + options.max_tokens > context_limit:
            raise ValueError("Input plus max_tokens exceeds the checkpoint context length")

    def _move_inputs(self, inputs: dict) -> dict:
        """Move nested input tensors, casting floating point values only."""
        import torch
        dtype = getattr(torch, self.load_options.dtype)
        device = self.load_options.device
        def move(value):
            if isinstance(value, torch.Tensor):
                return value.to(device=device, dtype=dtype if value.is_floating_point() else value.dtype)
            if isinstance(value, list):
                return [move(item) for item in value]
            if isinstance(value, tuple):
                return tuple(move(item) for item in value)
            if isinstance(value, dict):
                return {key: move(item) for key, item in value.items()}
            return value
        return {name: move(value) for name, value in inputs.items()}

    def _generation_kwargs(self, options: GenerationOptions) -> dict:
        """Translate common options plus the native MiniCPM compression argument."""
        kwargs = options.to_transformers_kwargs()
        if self.family == "minicpm_v46":
            kwargs["downsample_mode"] = options.downsample_mode
        return kwargs

    def _answer_tokens(self, outputs, input_tokens: int):
        """Native decoder-only outputs contain the prompt prefix."""
        return outputs[0][input_tokens:]

    def generate(self, prompt: str, *, images: Sequence[Image.Image] | None = None,
                 options: GenerationOptions | None = None,
                 system_prompt: str | None = None,
                 allowed_responses: Sequence[str] | None = None) -> Iterator[str]:
        """Yield unmodified generated text, optionally restricting allowed responses.

        Args: prompt/images/options supply the request; system_prompt is a real
            system message; allowed_responses limits native decoding to exact
            response texts followed by EOS, without repairing generated output.
        Yields: The complete decoded answer, excluding any input-side prefill.
        """
        import torch
        self.last_metrics = {}
        if self._model is None or self._processor is None:
            raise RuntimeError("Model is not loaded; call load() first")
        options = options or GenerationOptions()
        self._validate_options(options)
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must contain text")
        if system_prompt is not None and (not isinstance(system_prompt, str) or not system_prompt.strip()):
            raise ValueError("system_prompt must be nonempty text when supplied")
        torch.cuda.synchronize(self.load_options.device)
        started = perf_counter()
        prepared = self._prepare_images(images, options)
        try:
            input_kwargs = {"system_prompt": system_prompt} if system_prompt else {}
            inputs, input_tokens = self._prepare_inputs(prompt, prepared, options, **input_kwargs)
            kwargs = self._generation_kwargs(options)
            if allowed_responses is not None:
                if self.family == "minicpm_v26":
                    raise ValueError("Constrained responses require a native CUDA model; legacy MiniCPM-V 2.6 is unsupported")
                constraint = ResponseConstraint(self._processor.tokenizer, allowed_responses, input_tokens)
                if options.max_tokens < constraint.max_new_tokens:
                    raise ValueError(f"max_tokens must be at least {constraint.max_new_tokens} for all allowed responses and EOS")
                kwargs.update(
                    prefix_allowed_tokens_fn=constraint,
                    max_new_tokens=constraint.max_new_tokens,
                    eos_token_id=constraint.eos_token_id,
                    min_new_tokens=0,
                    forced_bos_token_id=None, forced_eos_token_id=None,
                )
            index = torch.device(self.load_options.device).index
            index = torch.cuda.current_device() if index is None else index
            with torch.inference_mode(), torch.random.fork_rng(devices=[index]):
                torch.random.default_generator.manual_seed(options.seed)
                torch.cuda.default_generators[index].manual_seed(options.seed)
                outputs = self._model.generate(**inputs, **kwargs)
            torch.cuda.synchronize(self.load_options.device)
            generated = self._answer_tokens(outputs, input_tokens)
            answer = self._processor.decode(generated, skip_special_tokens=True)
            self.last_metrics = {
                "input_tokens": input_tokens, "output_tokens": len(generated),
                "request_s": perf_counter() - started,
                "image_count": len(prepared), "image_sizes": [list(image.size) for image in prepared],
                "generation_options": asdict(options), "buffered_output": True,
                "system_prompt": system_prompt,
                "assistant_prefill": self.assistant_prefill,
                "allowed_responses": list(allowed_responses) if allowed_responses is not None else None,
                "effective_max_new_tokens": kwargs["max_new_tokens"],
            }
            yield answer
        finally:
            for image in prepared:
                image.close()

    def unload(self) -> None:
        """Release this wrapper's references and CUDA allocator cache."""
        self._model = None
        self._processor = None
        self._snapshot = None
        gc.collect()
        import torch
        if torch.cuda.is_available():
            with torch.cuda.device(self.load_options.device):
                torch.cuda.synchronize()
                torch.cuda.empty_cache()

    def __repr__(self) -> str:
        """Describe the checkpoint without loading or inspecting GPU tensors."""
        return f"{type(self).__name__}(checkpoint={self.model_id!r}, quantization={self.load_options.quantization!r})"
