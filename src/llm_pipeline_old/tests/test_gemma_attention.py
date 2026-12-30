"""Regress Gemma's eager-only audio tower without loading checkpoint weights."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from models_old.cuda_options import ModelLoadOptions
from models_old.gemma4_cuda import Gemma4CUDA
from models_old.qwen35_cuda import Qwen35CUDA


class GemmaAttentionTests(unittest.TestCase):
    """Keep the chosen text backend while satisfying the audio tower's contract."""

    def test_only_audio_uses_eager_and_models_without_audio_keep_requested_backend(
        self,
    ):
        """The workaround must not globally disable optimized text/vision attention."""
        audio = SimpleNamespace(audio_config=object())
        no_audio = SimpleNamespace(audio_config=None)
        for requested in ("sdpa", "eager", "flash_attention_2"):
            wrapper = Gemma4CUDA(
                autoload=False,
                load_options=ModelLoadOptions(attn_implementation=requested),
            )
            self.assertEqual(
                wrapper._attention_implementation(audio),
                {"": requested, "audio_config": "eager"},
            )
            self.assertEqual(wrapper._attention_implementation(no_audio), requested)
        self.assertEqual(
            Qwen35CUDA(autoload=False)._attention_implementation(audio), "sdpa"
        )

    def test_native_loader_receives_component_mapping_without_mutating_kwargs(self):
        """Exercise the shared loader so a valid override cannot be lost en route."""
        wrapper = Gemma4CUDA(autoload=False)
        config = SimpleNamespace(model_type="gemma4", audio_config=object())
        original = {"attn_implementation": "sdpa", "local_files_only": True}
        with (
            patch("transformers.AutoConfig.from_pretrained", return_value=config),
            patch("transformers.AutoProcessor.from_pretrained"),
            patch("transformers.AutoModelForImageTextToText.from_pretrained") as load,
        ):
            wrapper._load_components("/tmp/local-fixture", original)
        self.assertEqual(
            load.call_args.kwargs["attn_implementation"],
            {"": "sdpa", "audio_config": "eager"},
        )
        self.assertEqual(original["attn_implementation"], "sdpa")

    def test_actual_transformers_gemma_constructor_accepts_mapping(self):
        """Reproduce the installed-library failure and verify the mapped fix on meta."""
        from accelerate import init_empty_weights
        from transformers import (
            AutoModelForImageTextToText,
            Gemma4AudioConfig,
            Gemma4Config,
        )

        wrapper = Gemma4CUDA(autoload=False)
        config = Gemma4Config(audio_config=Gemma4AudioConfig(), vision_config=None)
        with (
            init_empty_weights(),
            self.assertRaisesRegex(ValueError, "Gemma4AudioModel"),
        ):
            AutoModelForImageTextToText.from_config(config, attn_implementation="sdpa")
        with init_empty_weights():
            model = AutoModelForImageTextToText.from_config(
                config,
                attn_implementation=wrapper._attention_implementation(config),
            )
        self.assertEqual(model.config.text_config._attn_implementation, "sdpa")
        self.assertEqual(model.config.audio_config._attn_implementation, "eager")
