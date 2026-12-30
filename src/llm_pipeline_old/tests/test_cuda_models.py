"""Offline CUDA adapter tests: no source checkpoints or weight downloads."""

from contextlib import nullcontext
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image

from llm_pipeline_old.config import ModelConfig, load_config
from llm_pipeline_old.inference.cuda import CUDASession
from llm_pipeline_old.inference.registry import default_models
from llm_pipeline_old.inference.runner import generate_one
from llm_pipeline_old.run_loader import load_result
from llm_pipeline_old.types import PreparedPrompt
from models_old.cuda_catalog import CUDA_MODELS
from models_old.cuda_options import GenerationOptions, ModelLoadOptions
from models_old.download_models import download_plan, execute_plan, main
from models_old.gemma4_cuda import Gemma4CUDA
from models_old.internvl35_cuda import InternVL35CUDA
from models_old.minicpm_v_cuda import MiniCPMVCUDA
from models_old.qwen35_cuda import Qwen35CUDA

ROOT = Path(__file__).resolve().parents[3]


class CUDAConfigurationTests(unittest.TestCase):
    """Verify a complete selectable catalog and backward-compatible Mac IDs."""

    def test_baseline_resolves_every_model_without_loading(self):
        config = load_config(ROOT / "experiments/configs/baseline_rtx5080.yaml")
        self.assertEqual(len(config.models), 13)
        for model in config.models:
            session = default_models()[model.id](model)
            self.assertIsNone(session.vlm.model)
            self.assertTrue(session.load_options.local_files_only)
            self.assertRegex(session.load_options.revision, r"^[0-9a-f]{40}$")
        self.assertIn("qwen35_9b", default_models())
        self.assertIn("gemma4_12b", default_models())

    def test_original_baseline_still_loads(self):
        config = load_config(ROOT / "experiments/configs/baseline.yaml")
        self.assertEqual([m.id for m in config.models], ["qwen35_9b", "gemma4_12b"])

    def test_prepare_and_family_imports_do_not_import_gpu_libraries(self):
        code = """
import sys
from llm_pipeline.inference.registry import default_models
from models.download_models import download_plan
assert len(download_plan(all_models=True)) == 16
assert len(default_models()) == 24
assert 'torch' not in sys.modules
assert 'transformers' not in sys.modules
assert 'mlx' not in sys.modules
"""
        subprocess.run(
            [sys.executable, "-c", code], cwd=ROOT, check=True, capture_output=True
        )

    def test_invalid_settings_fail_before_loading(self):
        for settings in (
            {"device": "cpu"},
            {"quantization": "q4_k_m"},
            {"top_p": 0},
            {"top_k": True},
            {"temperature": "warm"},
            {"seed": -1},
            {"max_input_tokens": 0},
            {"local_files_only": "false"},
            {"image_max_edge": False},
            {"quantization": False},
            {"quantization": ""},
        ):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                ModelConfig(id="qwen35_4b_cuda", **settings)

    def test_checkpoint_override_requires_its_own_revision(self):
        with self.assertRaisesRegex(ValueError, "revision"):
            CUDASession(ModelConfig(id="qwen35_4b_cuda", checkpoint="other/repo"))

    def test_unavailable_thinking_and_family_controls_are_rejected(self):
        for settings in ({"enable_thinking": True}, {"downsample_mode": "4x"}):
            with self.assertRaises(ValueError):
                CUDASession(ModelConfig(id="internvl35_4b_cuda", **settings))
        with self.assertRaisesRegex(ValueError, "thinking_budget"):
            CUDASession(
                ModelConfig(
                    id="qwen35_4b_cuda", enable_thinking=True, thinking_budget=50
                )
            )
        with self.assertRaisesRegex(ValueError, "max_image_tiles"):
            CUDASession(ModelConfig(id="qwen35_4b_cuda", max_image_tiles=9))

    def test_precision_overrides_and_family_defaults(self):
        small = CUDASession(ModelConfig(id="minicpm_v46_cuda"))
        self.assertEqual(small.load_options.quantization, "none")
        overridden = CUDASession(
            ModelConfig(id="internvl35_2b_cuda", quantization="none")
        )
        self.assertEqual(overridden.load_options.quantization, "none")
        self.assertEqual(CUDA_MODELS["qwen35_08b_cuda"].quantization, "int8")


class CUDADownloadTests(unittest.TestCase):
    """Dry runs must never access the Hub; execution must pin and filter files."""

    def test_dry_run_never_calls_hub(self):
        with (
            patch(
                "huggingface_hub.snapshot_download",
                side_effect=AssertionError("No network"),
            ),
            patch("builtins.print"),
        ):
            self.assertEqual(main(["--all"]), 0)
        plan = download_plan(all_models=True)
        self.assertEqual(len(plan), 16)
        self.assertAlmostEqual(sum(e["source_gb"] for e in plan), 204.585, places=2)

    def test_explicit_download_preserves_pins_and_skips_duplicate_formats(self):
        plan = download_plan(
            model_ids=["ministral3_8b_cuda"], cache_dir="/tmp/example-cache"
        )
        with (
            patch(
                "huggingface_hub.snapshot_download", return_value="/tmp/snapshot"
            ) as download,
            patch("builtins.print"),
        ):
            result = execute_plan(plan)
        kwargs = download.call_args.kwargs
        self.assertRegex(kwargs["revision"], r"^[0-9a-f]{40}$")
        self.assertIn("consolidated*.safetensors", kwargs["ignore_patterns"])
        self.assertEqual(kwargs["cache_dir"], "/tmp/example-cache")
        self.assertEqual(result[0]["snapshot"], "/tmp/snapshot")

    def test_missing_offline_snapshot_never_enables_network(self):
        model = Qwen35CUDA(autoload=False)
        with patch(
            "huggingface_hub.snapshot_download", side_effect=OSError("not cached")
        ) as download:
            with self.assertRaisesRegex(RuntimeError, "Download"):
                model._resolve_snapshot()
        self.assertTrue(download.call_args.kwargs["local_files_only"])

    def test_denied_model_does_not_prevent_later_download(self):
        from huggingface_hub.errors import GatedRepoError

        plan = download_plan(model_ids=["minicpm_v26_cuda", "minicpm_v46_cuda"])
        response = SimpleNamespace(status_code=403, headers={}, request=None)
        with (
            patch(
                "huggingface_hub.snapshot_download",
                side_effect=[
                    GatedRepoError("Account is not authorized", response=response),
                    "/tmp/snapshot46",
                ],
            ) as download,
            patch("builtins.print"),
        ):
            results = execute_plan(plan)
        self.assertEqual(download.call_count, 2)
        self.assertEqual(
            [entry["status"] for entry in results], ["failed", "downloaded"]
        )
        self.assertIn("GatedRepoError", results[0]["error"])
        self.assertEqual(
            results[0]["access_url"], "https://huggingface.co/openbmb/MiniCPM-V-2_6"
        )
        self.assertEqual(results[1]["snapshot"], "/tmp/snapshot46")
        self.assertEqual(download.call_args.kwargs["revision"], plan[1]["revision"])

    def test_cli_partial_failure_has_summary_and_nonzero_exit(self):
        with (
            patch(
                "huggingface_hub.snapshot_download",
                side_effect=[OSError("connection failed"), "/tmp/snapshot46"],
            ),
            patch("builtins.print") as output,
        ):
            status = main(
                ["--models", "minicpm_v26_cuda", "minicpm_v46_cuda", "--execute"]
            )
        self.assertEqual(status, 1)
        summary = json.loads(output.call_args.args[0])
        self.assertEqual(summary["mode"], "download_summary")
        self.assertEqual(summary["completed_count"], 1)
        self.assertEqual(summary["failed_count"], 1)

    def test_cli_success_has_zero_exit(self):
        with (
            patch("huggingface_hub.snapshot_download", return_value="/tmp/snapshot"),
            patch("builtins.print") as output,
        ):
            self.assertEqual(main(["--models", "minicpm_v46_cuda", "--execute"]), 0)
        summary = json.loads(output.call_args.args[0])
        self.assertEqual(summary["completed_count"], 1)
        self.assertEqual(summary["failed_count"], 0)

    def test_user_interrupt_stops_downloads(self):
        plan = download_plan(model_ids=["qwen35_4b_cuda", "minicpm_v46_cuda"])
        with (
            patch(
                "huggingface_hub.snapshot_download", side_effect=KeyboardInterrupt
            ) as download,
            patch("builtins.print"),
        ):
            with self.assertRaises(KeyboardInterrupt):
                execute_plan(plan)
        self.assertEqual(download.call_count, 1)


class CUDAInputTests(unittest.TestCase):
    """Exercise real tensors with mocked placement; no CUDA or weights needed."""

    def test_float_pixels_cast_but_integer_geometry_and_tokens_keep_dtype(self):
        import torch

        wrapper = Qwen35CUDA(autoload=False)
        inputs = {
            "input_ids": torch.tensor([[1, 2]], dtype=torch.int64),
            "pixel_values": torch.ones(1, 3, 2, 2),
            "image_grid_thw": torch.tensor([[1, 2, 3]], dtype=torch.int32),
        }
        calls = []

        def moved(tensor, **kwargs):
            calls.append((tensor, kwargs))
            return tensor

        with patch.object(torch.Tensor, "to", new=moved):
            wrapper._move_inputs(inputs)
        self.assertEqual(calls[0][1]["dtype"], torch.int64)
        self.assertEqual(calls[1][1]["dtype"], torch.bfloat16)
        self.assertEqual(calls[2][1]["dtype"], torch.int32)

    def test_prompt_and_images_are_attached_once_and_input_is_not_mutated(self):
        import torch

        wrapper = Qwen35CUDA(autoload=False)
        wrapper._processor = MagicMock()
        wrapper._processor.apply_chat_template.return_value = {
            "input_ids": torch.tensor([[1, 2]])
        }
        wrapper._model = SimpleNamespace(
            config=SimpleNamespace(max_position_embeddings=4096)
        )
        original = Image.new("RGB", (1200, 600))
        prepared = wrapper._prepare_images(
            [original], GenerationOptions(image_max_edge=512)
        )
        try:
            with patch.object(wrapper, "_move_inputs", side_effect=lambda x: x):
                wrapper._prepare_inputs("EXACT PROMPT", prepared, GenerationOptions())
            messages = wrapper.processor.apply_chat_template.call_args.args[0]
            self.assertEqual(len(messages), 1)
            self.assertEqual(messages[0]["role"], "user")
            self.assertEqual(messages[0]["content"][-1]["text"], "EXACT PROMPT")
            self.assertEqual(prepared[0].size, (512, 256))
            self.assertEqual(original.size, (1200, 600))
        finally:
            original.close()
            for image in prepared:
                image.close()

    def test_context_overflow_fails_instead_of_truncating(self):
        wrapper = Qwen35CUDA(autoload=False)
        wrapper._model = SimpleNamespace(
            config=SimpleNamespace(max_position_embeddings=100)
        )
        with self.assertRaisesRegex(ValueError, "no truncation"):
            wrapper._check_input_length(60, GenerationOptions(max_input_tokens=50))
        with self.assertRaisesRegex(ValueError, "context"):
            wrapper._check_input_length(60, GenerationOptions(max_tokens=50))

    def test_family_image_options_are_mapped_to_processor_arguments(self):
        intern = InternVL35CUDA(autoload=False)
        self.assertEqual(
            intern._processor_kwargs(GenerationOptions(max_image_tiles=2))[
                "processor_kwargs"
            ]["images_kwargs"],
            {"max_patches": 2},
        )
        mini = MiniCPMVCUDA(autoload=False)
        self.assertEqual(
            mini._processor_kwargs(GenerationOptions(downsample_mode="4x"))[
                "processor_kwargs"
            ]["images_kwargs"]["downsample_mode"],
            "4x",
        )

    def test_actual_native_internvl_processor_accepts_tiling_controls(self):
        """Use a synthetic tokenizer/image with the installed native processor."""
        from tokenizers import Tokenizer
        from tokenizers.models import WordLevel
        from tokenizers.pre_tokenizers import Whitespace
        from transformers import (
            PreTrainedTokenizerFast,
            GotOcr2ImageProcessor,
            InternVLProcessor,
            InternVLVideoProcessor,
        )

        backend = Tokenizer(
            WordLevel({"<unk>": 0, "<pad>": 1, "DECIDE": 2}, unk_token="<unk>")
        )
        backend.pre_tokenizer = Whitespace()
        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=backend,
            unk_token="<unk>",
            pad_token="<pad>",
            extra_special_tokens={
                "context_image_token": "<IMG_CONTEXT>",
                "start_image_token": "<img>",
                "end_image_token": "</img>",
                "video_token": "<video>",
            },
        )
        template = "{% for message in messages %}{% for part in message['content'] %}{% if part['type']=='image' %}<IMG_CONTEXT>{% else %}{{part['text']}}{% endif %}{% endfor %}{% endfor %}"
        processor = InternVLProcessor(
            image_processor=GotOcr2ImageProcessor(
                size={"height": 28, "width": 28}, crop_to_patches=True
            ),
            tokenizer=tokenizer,
            video_processor=InternVLVideoProcessor(),
            image_seq_length=4,
            chat_template=template,
        )
        wrapper = InternVL35CUDA(autoload=False)
        wrapper._processor = processor
        wrapper._model = SimpleNamespace(
            config=SimpleNamespace(max_position_embeddings=32768)
        )
        image = Image.new("RGB", (60, 30))
        try:
            with patch.object(
                wrapper, "_move_inputs", side_effect=lambda inputs: inputs
            ):
                inputs, count = wrapper._prepare_inputs(
                    "DECIDE", [image], GenerationOptions(max_image_tiles=2)
                )
            self.assertGreater(count, 1)
            self.assertEqual(tuple(inputs["pixel_values"].shape[-2:]), (28, 28))
            self.assertEqual(inputs["input_ids"].dtype.__str__(), "torch.int64")
        finally:
            image.close()

    def test_legacy_processor_disables_truncation_and_output_has_no_prompt_prefix(self):
        import torch

        wrapper = MiniCPMVCUDA("openbmb/MiniCPM-V-2_6", autoload=False)
        wrapper._processor = MagicMock()
        wrapper._processor.return_value = {
            "input_ids": torch.tensor([[1, 2]]),
            "image_sizes": [],
        }
        wrapper._model = SimpleNamespace(
            config=SimpleNamespace(max_position_embeddings=32768)
        )
        image = Image.new("RGB", (4, 4))
        try:
            with patch.object(wrapper, "_move_inputs", side_effect=lambda x: x):
                inputs, count = wrapper._prepare_inputs(
                    "DECIDE", [image], GenerationOptions()
                )
            self.assertIsNone(wrapper.processor.call_args.kwargs["max_length"])
            self.assertNotIn("image_sizes", inputs)
            self.assertEqual(count, 2)
            output = torch.tensor([[7, 8]])
            self.assertEqual(wrapper._answer_tokens(output, 2).tolist(), [7, 8])
            self.assertEqual(
                Qwen35CUDA(autoload=False)._answer_tokens(output, 1).tolist(), [8]
            )
        finally:
            image.close()


class CUDALifecycleTests(unittest.TestCase):
    """Validate loading failures, generated answers and persisted metadata."""

    def test_quantization_policy_has_correct_compute_dtype_and_exclusions(self):
        import torch

        policy = Qwen35CUDA(autoload=False)._quantization_config()
        self.assertTrue(policy.load_in_4bit)
        self.assertEqual(policy.bnb_4bit_compute_dtype, torch.bfloat16)
        self.assertIn("visual", policy.llm_int8_skip_modules)
        unquantized = Qwen35CUDA(
            load_options=ModelLoadOptions(quantization="none"), autoload=False
        )
        self.assertIsNone(unquantized._quantization_config())

    def test_native_loader_rejects_prequantized_source(self):
        wrapper = Qwen35CUDA(autoload=False)
        with (
            patch(
                "transformers.AutoConfig.from_pretrained",
                return_value=SimpleNamespace(
                    model_type="qwen3_5", quantization_config={"quant_method": "fp8"}
                ),
            ),
            patch("transformers.AutoModelForImageTextToText.from_pretrained") as load,
        ):
            with self.assertRaisesRegex(ValueError, "unquantized"):
                wrapper._load_components("/tmp/local", {})
            load.assert_not_called()

    def test_no_cuda_does_not_fall_back_or_download(self):
        wrapper = Qwen35CUDA(autoload=False)
        with (
            patch("torch.cuda.is_available", return_value=False),
            patch.object(wrapper, "_resolve_snapshot") as snapshot,
        ):
            with self.assertRaisesRegex(RuntimeError, "CUDA unavailable"):
                wrapper.load()
            snapshot.assert_not_called()

    def test_greedy_decoding_omits_sampling_only_options(self):
        kwargs = GenerationOptions(temperature=0).to_transformers_kwargs()
        self.assertFalse(kwargs["do_sample"])
        self.assertNotIn("temperature", kwargs)
        self.assertNotIn("top_p", kwargs)
        self.assertNotIn("top_k", kwargs)

    def test_wrapper_generate_decodes_only_answer_and_records_metrics(self):
        import torch

        wrapper = Qwen35CUDA(autoload=False)
        wrapper._processor = MagicMock()
        wrapper._processor.decode.return_value = '{"action":"WAIT"}'
        wrapper._model = MagicMock()
        wrapper._model.generate.return_value = torch.tensor([[1, 2, 7, 8]])
        with (
            patch.object(
                wrapper,
                "_prepare_inputs",
                return_value=({"input_ids": torch.tensor([[1, 2]])}, 2),
            ),
            patch("torch.cuda.synchronize"),
            patch("torch.random.fork_rng", return_value=nullcontext()),
            patch("torch.cuda.default_generators", (MagicMock(),)),
        ):
            answer = "".join(
                wrapper.generate("DECIDE", options=GenerationOptions(temperature=0))
            )
        self.assertEqual(answer, '{"action":"WAIT"}')
        self.assertEqual(wrapper.processor.decode.call_args.args[0].tolist(), [7, 8])
        self.assertEqual(wrapper.last_metrics["output_tokens"], 2)
        self.assertTrue(wrapper.last_metrics["buffered_output"])

    def test_session_passes_exact_frozen_prompt_and_runner_preserves_metrics(self):
        session = CUDASession(ModelConfig(id="qwen35_4b_cuda"))
        prompt = PreparedPrompt("sample", "variant", "EXACT", None, {}, {})

        def generated(*args, **kwargs):
            session.vlm.last_metrics = {"output_tokens": 3}
            yield "answer"

        with patch.object(session.vlm, "generate", side_effect=generated) as generate:
            result = generate_one(session, prompt)
        self.assertEqual(generate.call_args.args, ("EXACT",))
        self.assertEqual(result.raw_text, "answer")
        self.assertEqual(result.metadata["request"]["output_tokens"], 3)

    def test_failed_image_load_does_not_keep_previous_request_metrics(self):
        session = CUDASession(ModelConfig(id="qwen35_4b_cuda"))
        session.vlm.last_metrics = {"output_tokens": 999}
        prompt = PreparedPrompt(
            "sample", "variant", "EXACT", Path("/missing/camera.jpg"), {}, {}
        )
        result = generate_one(session, prompt)
        self.assertEqual(result.status, "error")
        self.assertEqual(result.metadata["request"], {})

    def test_legacy_variant_survives_local_checkpoint_override(self):
        session = CUDASession(
            ModelConfig(
                id="minicpm_v26_cuda",
                checkpoint="/tmp/renamed-model",
                revision="local",
                trust_remote_code=True,
            )
        )
        self.assertEqual(session.vlm.family, "minicpm_v26")

    def test_loader_cleanup_does_not_mask_original_error(self):
        wrapper = Qwen35CUDA(autoload=False)
        with (
            patch("torch.cuda.is_available", return_value=True),
            patch("torch.cuda.get_device_properties"),
            patch.object(wrapper, "_resolve_snapshot", return_value="/tmp/example"),
            patch.object(
                wrapper, "_load_components", side_effect=ValueError("source failure")
            ),
            patch.object(
                wrapper, "unload", side_effect=RuntimeError("cleanup failure")
            ),
        ):
            with self.assertRaisesRegex(ValueError, "source failure"):
                wrapper.load()

    def test_actual_transformers_random_model_generation_without_weights(self):
        """Exercise real generate(), not downloaded weights, with a tiny CPU LM."""
        import torch
        from transformers import Qwen2Config, Qwen2ForCausalLM

        model = Qwen2ForCausalLM(
            Qwen2Config(
                vocab_size=32,
                hidden_size=16,
                intermediate_size=32,
                num_hidden_layers=1,
                num_attention_heads=2,
                num_key_value_heads=2,
                max_position_embeddings=128,
                bos_token_id=1,
                eos_token_id=2,
                pad_token_id=0,
            )
        ).eval()
        wrapper = Qwen35CUDA(autoload=False)
        wrapper._model = model
        wrapper._processor = MagicMock()
        wrapper._processor.decode.side_effect = lambda tokens, **kwargs: str(
            tokens.tolist()
        )
        inputs = {
            "input_ids": torch.tensor([[1, 3, 4]]),
            "attention_mask": torch.ones((1, 3), dtype=torch.int64),
        }
        with (
            patch.object(wrapper, "_prepare_inputs", return_value=(inputs, 3)),
            patch("torch.cuda.synchronize"),
            patch("torch.random.fork_rng", return_value=nullcontext()),
            patch("torch.cuda.default_generators", (MagicMock(),)),
        ):
            answer = "".join(
                wrapper.generate(
                    "DECIDE", options=GenerationOptions(temperature=0, max_tokens=3)
                )
            )
        self.assertTrue(answer.startswith("["))
        self.assertLessEqual(wrapper.last_metrics["output_tokens"], 3)
        self.assertGreater(wrapper.last_metrics["output_tokens"], 0)

    def test_old_and_new_saved_results_reload(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result.json"
            doc = {
                "model_id": "old",
                "status": "ok",
                "raw_text": "answer",
                "elapsed_s": 1.0,
                "error": None,
            }
            path.write_text(json.dumps(doc))
            self.assertEqual(load_result(path).metadata, {})
            doc["metadata"] = {"backend": "transformers_cuda"}
            path.write_text(json.dumps(doc))
            self.assertEqual(load_result(path).metadata["backend"], "transformers_cuda")


if __name__ == "__main__":
    unittest.main()
