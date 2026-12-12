"""MiniCPM-V 4.6 native and 2.6 custom-code CUDA wrappers.

2.6 uses its processor/generate methods directly to avoid chat()'s truncation
and default beam search. Its gated snapshot and Python dependencies must be
downloaded/installed explicitly; checkpoint compatibility needs a real smoke run.
"""

import json
from pathlib import Path

from .cuda_vlm import CUDAVLM, GenerationOptions, ModelLoadOptions


class MiniCPMVCUDA(CUDAVLM):
    """Select the native 4.6 or legacy 2.6 path from the exact checkpoint ID."""

    family = "minicpm_v46"
    default_checkpoint = "openbmb/MiniCPM-V-4.6"
    model_types = ("minicpmv4_6",)
    supports_thinking = True

    def __init__(self, checkpoint=None, *, load_options=None, logger=None, autoload=True, variant=None):
        """Configure the family before delegating optional immediate loading."""
        if variant is None and checkpoint:
            local_config = Path(checkpoint).expanduser() / "config.json"
            if local_config.is_file():
                document = json.loads(local_config.read_text())
                variant = "minicpm_v26" if document.get("model_type") == "minicpmv" else "minicpm_v46"
            elif "2_6" in checkpoint:
                variant = "minicpm_v26"
        if variant is not None and variant not in {"minicpm_v26", "minicpm_v46"}:
            raise ValueError("variant must be minicpm_v26 or minicpm_v46")
        if variant == "minicpm_v26":
            self.family = "minicpm_v26"
            self.supports_thinking = False
        super().__init__(checkpoint, load_options=load_options, logger=logger, autoload=autoload)

    def _load_components(self, snapshot, kwargs):
        """Load 4.6 natively; use explicit local custom code for the 2.6 source."""
        if self.family != "minicpm_v26":
            return super()._load_components(snapshot, kwargs)
        if not self.load_options.trust_remote_code:
            raise ValueError("MiniCPM-V 2.6 requires trust_remote_code=true for its pinned local Python files")
        if self.load_options.attn_implementation == "eager":
            raise ValueError("MiniCPM-V 2.6 supports sdpa or flash_attention_2, not eager")
        from transformers import AutoConfig, AutoModel, AutoProcessor
        config = AutoConfig.from_pretrained(snapshot, trust_remote_code=True, local_files_only=True)
        if config.model_type != "minicpmv" or getattr(config, "version", None) != 2.6:
            raise ValueError("Expected the MiniCPM-V 2.6 unquantized source checkpoint")
        processor = AutoProcessor.from_pretrained(snapshot, trust_remote_code=True, local_files_only=True)
        self._processor = processor
        # Local legacy code delegates model construction to a Transformers 4-era
        # class; torch_dtype is its documented argument, rather than dtype.
        kwargs = dict(kwargs)
        kwargs["torch_dtype"] = kwargs.pop("dtype")
        return AutoModel.from_pretrained(snapshot, **kwargs), processor

    def _prepare_inputs(self, prompt, images, options, *, system_prompt=None):
        """Use the 2.6 placeholder convention and avoid processor truncation."""
        if self.family != "minicpm_v26":
            return super()._prepare_inputs(prompt, images, options, system_prompt=system_prompt)
        if not images:
            raise ValueError("MiniCPM-V 2.6 requires an attached image in this adapter")
        tokenizer = self._processor.tokenizer
        text = "\n".join(["(<image>./</image>)"] * len(images) + [prompt])
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": text})
        formatted = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True)
        inputs = self._processor(
            [formatted], [images], max_slice_nums=options.max_image_tiles,
            return_tensors="pt", max_length=None,
        )
        inputs.pop("image_sizes", None)
        token_count = inputs["input_ids"].shape[-1]
        self._check_input_length(token_count, options)
        return self._move_inputs(inputs), token_count

    def _generation_kwargs(self, options):
        """Use actual greedy/sampling controls rather than legacy chat defaults."""
        kwargs = super()._generation_kwargs(options)
        if self.family == "minicpm_v26":
            kwargs.update(tokenizer=self._processor.tokenizer, decode_text=False, stream=False)
        return kwargs

    def _answer_tokens(self, outputs, input_tokens):
        """Legacy inputs_embeds generation returns new tokens without a prefix."""
        if self.family == "minicpm_v26":
            return outputs[0]
        return super()._answer_tokens(outputs, input_tokens)
