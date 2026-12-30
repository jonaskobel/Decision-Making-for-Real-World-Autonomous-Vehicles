"""Behavioral checks for additive GGUF integration, without weights or a GPU."""

import base64
from dataclasses import replace
import hashlib
import io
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
from llm_pipeline_old.inference.registry import default_models
from llm_pipeline_old.inference.runner import generate_one, ModelRunner
from llm_pipeline_old.__main__ import main
from llm_pipeline_old.types import PreparedPrompt
from models_old.download_large_models import verify_artifact
from models_old.download_large_models import main as download_main
from models_old.gguf_session import GGUFSession
from models_old.gguf_catalog import Artifact, GGUF_MODELS, ROOT

SCHEMA = {
    "type": "object",
    "properties": {"action": {"type": "string", "enum": ["WAIT", "PROCEED"]}},
    "required": ["action"],
    "additionalProperties": False,
}


def prompt(image=None):
    """Use actual system-resource provenance and distinct user evidence."""
    return PreparedPrompt(
        "sample_test",
        "readable",
        "SYSTEM\nRULE\n\nEGO\nKEEP ALL EVIDENCE",
        image,
        SCHEMA,
        {"system_text": "RULE"},
    )


def session(config=None, *, input_tokens=100, answer=None):
    """Replace only process/transport; exercise message and result handling."""
    model = GGUFSession(config or ModelConfig(id="qwen38_27b_gguf"))
    model._process = SimpleNamespace(poll=lambda: None)
    model.calls = []
    if answer is None:
        answer = {
            "choices": [
                {"message": {"content": '{"action":"WAIT"}'}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": input_tokens, "completion_tokens": 5},
        }

    def request(endpoint, payload):
        model.calls.append((endpoint, payload))
        return (
            {"input_tokens": input_tokens}
            if endpoint.endswith("input_tokens")
            else answer
        )

    model._request = request
    return model


class IntegrationConfigurationTests(unittest.TestCase):
    """Keep old registry/configuration behavior and explicit modality selection."""

    def test_imports_and_prepare_factories_are_offline_and_gpu_free(self):
        code = """
import sys
from llm_pipeline.config import load_config
from llm_pipeline import LLMPipeline
from llm_pipeline.inference.registry import default_models
config = load_config('experiments/configs/large_models_text.yaml')
pipeline = LLMPipeline(config)
assert len(config.models) == 6
assert len(default_models()) == 24
assert {model.id for model in config.models} <= set(pipeline.runner.factories)
assert 'models.gguf_session' not in sys.modules
assert all(name not in sys.modules for name in ('torch', 'transformers', 'mlx'))
"""
        subprocess.run(
            [sys.executable, "-c", code], cwd=ROOT, check=True, capture_output=True
        )

    def test_text_and_image_configs_cover_the_six_selected_models(self):
        text = load_config(ROOT / "experiments/configs/large_models_text.yaml")
        image = load_config(ROOT / "experiments/configs/large_models_image.yaml")
        self.assertEqual({model.id for model in text.models}, set(GGUF_MODELS))
        self.assertEqual(
            {model.id for model in image.models}, set(GGUF_MODELS) - {"gpt_oss20b_gguf"}
        )
        self.assertTrue(all(not variant.include_image for variant in text.variants))
        self.assertTrue(all(variant.include_image for variant in image.variants))
        self.assertTrue(set(GGUF_MODELS).issubset(default_models()))

    def test_default_registry_constructs_all_six_sessions_without_loading(self):
        config = load_config(ROOT / "experiments/configs/large_models_text.yaml")
        with (
            patch("subprocess.Popen") as spawn,
            patch.object(GGUFSession, "load") as load,
        ):
            for model in config.models:
                backend = ModelRunner().factories[model.id](model)
                self.assertIsInstance(backend, GGUFSession)
                self.assertIsNone(backend._process)
                self.assertEqual(backend.config, model)
        spawn.assert_not_called()
        load.assert_not_called()

    def test_legacy_loading_settings_are_not_silently_ignored(self):
        for overrides in (
            {"quantization": "nf4"},
            {"cache_dir": "/tmp/somewhere"},
            {"checkpoint": "other/repo"},
            {"revision": "main"},
            {"local_files_only": False},
            {"device": "cuda:1"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                GGUFSession(ModelConfig(id="qwen38_27b_gguf", **overrides))

    def test_cli_rejects_empty_limit_and_unconfigured_model_before_outputs(self):
        args = [
            "prepare",
            "--config",
            str(ROOT / "experiments/configs/large_models_text.yaml"),
            "--samples",
            "/nonexistent",
        ]
        for extra in (["--limit", "0"], ["--models", "not_configured"]):
            with self.subTest(extra=extra), self.assertRaises(SystemExit):
                main(args + extra)

    def test_artifact_sets_include_all_shards_projectors_and_pinned_hashes(self):
        for spec in GGUF_MODELS.values():
            paths = [file.path for file in spec.files]
            self.assertIn(spec.model_file, paths)
            if spec.projector_file:
                self.assertIn(spec.projector_file, paths)
            self.assertRegex(spec.revision, "^[0-9a-f]{40}$")
            for file in spec.files:
                self.assertNotIn("..", Path(file.path).parts)
                self.assertFalse(Path(file.path).is_absolute())
                self.assertRegex(file.sha256, "^[0-9a-f]{64}$")
        self.assertEqual(
            sum("of-00002" in f.path for f in GGUF_MODELS["qwen4_35ba3b_gguf"].files), 2
        )


class ArtifactIntegrityTests(unittest.TestCase):
    """Never confuse incomplete downloads or changed files with usable weights."""

    def test_size_magic_and_hash_are_checked_independently(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.gguf"
            data = b"GGUF" + b"valid fixture"
            path.write_bytes(data)
            artifact = Artifact(path.name, len(data), hashlib.sha256(data).hexdigest())
            self.assertEqual(verify_artifact(path, artifact)["sha256"], artifact.sha256)
            path.write_bytes(data[:-1])
            with self.assertRaisesRegex(ValueError, "size"):
                verify_artifact(path, artifact)
            path.write_bytes(b"HTML" + data[4:])
            with self.assertRaisesRegex(ValueError, "GGUF"):
                verify_artifact(path, artifact)
            path.write_bytes(data[:-1] + b"X")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                verify_artifact(path, artifact)

    def test_missing_receipt_fails_before_any_server_spawn(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {"GGUF_ROOT": directory}),
        ):
            model = GGUFSession(ModelConfig(id="qwen38_27b_gguf"))
            with (
                patch("subprocess.Popen") as spawn,
                self.assertRaisesRegex(RuntimeError, "Download/verify"),
            ):
                model.load()
            spawn.assert_not_called()

    def test_partial_download_failure_does_not_skip_other_models(self):
        ids = ["qwen38_27b_gguf", "gpt_oss20b_gguf"]
        with patch(
            "models.download_large_models.download_model",
            side_effect=[OSError("connection lost"), {}],
        ) as download:
            with patch("builtins.print"):
                result = download_main(["--models", *ids, "--verify-only"])
        self.assertEqual(result, 1)
        self.assertEqual([call.args[0].id for call in download.call_args_list], ids)

    def test_download_preview_does_not_call_hub(self):
        with (
            patch("models.download_large_models.download_model") as download,
            patch("builtins.print"),
        ):
            self.assertEqual(download_main(["--models", "qwen38_27b_gguf"]), 0)
        download.assert_not_called()


class RequestBehaviorTests(unittest.TestCase):
    """Preserve evidence, roles, images, schemas and expanded-token limits."""

    def test_system_and_user_evidence_are_preserved_with_finite_action_grammar(self):
        model = session()
        self.assertEqual("".join(model.generate(prompt())), '{"action":"WAIT"}')
        endpoint, payload = model.calls[-1]
        self.assertEqual(endpoint, "/v1/chat/completions")
        self.assertEqual(
            payload["messages"],
            [
                {"role": "system", "content": "RULE"},
                {
                    "role": "user",
                    "content": [{"type": "text", "text": "EGO\nKEEP ALL EVIDENCE"}],
                },
            ],
        )
        self.assertNotIn("response_format", payload)
        allowed = model.metadata["request"]["allowed_responses"]
        self.assertEqual(allowed, ['{"action":"WAIT"}', '{"action":"PROCEED"}'])
        self.assertEqual(
            payload["grammar"],
            "root ::= " + " | ".join(json.dumps(value) for value in allowed),
        )
        self.assertEqual(payload["max_tokens"], model.config.max_tokens)
        self.assertFalse(payload["cache_prompt"])
        self.assertEqual(model.metadata["request"]["usage"]["completion_tokens"], 5)

    def test_general_schema_remains_bound_to_the_prepared_prompt(self):
        schema = {
            "type": "object",
            "properties": {"explanation": {"type": "string"}},
            "required": ["explanation"],
        }
        model = session(
            answer={
                "choices": [{"message": {"content": '{"explanation":"uncertain"}'}}]
            }
        )
        list(model.generate(replace(prompt(), response_schema=schema)))
        payload = model.calls[-1][1]
        self.assertEqual(payload["response_format"]["json_schema"]["schema"], schema)
        self.assertNotIn("grammar", payload)

    def test_native_final_headers_precede_only_the_finite_answer(self):
        for ident, prefix in (
            ("muse_glimmer30b_gguf", " to=user<|message|>"),
            ("gpt_oss20b_gguf", "<|channel|>final<|message|>"),
        ):
            model = session(ModelConfig(id=ident, enable_thinking=False))
            list(model.generate(prompt()))
            grammar = model.calls[-1][1]["grammar"]
            self.assertTrue(
                grammar.startswith(
                    "root ::= " + json.dumps(prefix) + " answer\nanswer ::="
                )
            )
            self.assertEqual(model.metadata["request"]["final_response_prefix"], prefix)

    def test_thinking_keeps_native_schema_and_reasoning_parser(self):
        model = session(ModelConfig(id="gpt_oss20b_gguf", enable_thinking=True))
        list(model.generate(prompt()))
        payload = model.calls[-1][1]
        self.assertNotIn("grammar", payload)
        self.assertEqual(payload["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertNotIn("allowed_responses", model.metadata["request"])

    def test_whitespace_or_outside_grammar_response_is_not_a_success(self):
        for content in (" \n\t", '{"action":"INVALID"}'):
            model = session(answer={"choices": [{"message": {"content": content}}]})
            result = generate_one(model, prompt())
            self.assertEqual(result.status, "error")
            self.assertEqual(result.metadata["request"]["final_content"], content)

    def test_image_resize_keeps_aspect_ratio_and_local_rgb_pixels(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "camera.png"
            Image.new("RGB", (1600, 800), "red").save(image)
            model = session(ModelConfig(id="qwen38_27b_gguf", image_max_edge=400))
            list(model.generate(prompt(image)))
            content = model.calls[-1][1]["messages"][-1]["content"]
            encoded = content[0]["image_url"]["url"].split(",", 1)[1]
            with Image.open(io.BytesIO(base64.b64decode(encoded))) as decoded:
                self.assertEqual(decoded.size, (400, 200))
                self.assertEqual(decoded.getpixel((1, 1)), (255, 0, 0))
            self.assertEqual(model.metadata["request"]["image_size"], [400, 200])

    def test_expanded_image_tokens_are_rejected_before_generation(self):
        config = ModelConfig(id="qwen38_27b_gguf", max_input_tokens=100)
        model = session(config, input_tokens=101)
        with self.assertRaisesRegex(ValueError, "not truncated"):
            list(model.generate(prompt()))
        self.assertEqual(
            [call[0] for call in model.calls], ["/v1/chat/completions/input_tokens"]
        )

    def test_exact_input_budget_is_allowed(self):
        model = session(
            ModelConfig(id="qwen38_27b_gguf", max_input_tokens=100), input_tokens=100
        )
        self.assertTrue(list(model.generate(prompt())))

    def test_gpt_oss_rejects_images_before_request(self):
        model = session(ModelConfig(id="gpt_oss20b_gguf"))
        with self.assertRaisesRegex(ValueError, "text only"):
            list(model.generate(prompt(Path("missing_image.jpg"))))
        self.assertEqual(model.calls, [])

    def test_empty_final_answer_and_backend_truncation_are_errors(self):
        for answer in (
            {
                "choices": [
                    {
                        "message": {"content": None, "reasoning_content": "reasoning"},
                        "finish_reason": "length",
                    }
                ]
            },
            {
                "choices": [{"message": {"content": '{"action":"WAIT"}'}}],
                "truncated": True,
            },
        ):
            model = session(answer=answer)
            result = generate_one(model, prompt())
            self.assertEqual(result.status, "error")
            self.assertEqual(result.metadata["backend"], "llama_cpp_local")

    def test_runner_loads_once_and_always_unloads_after_generation_failure(self):
        events = []

        class FailingSession:
            model_id = "test_model"

            def load(self):
                events.append("load")

            def generate(self, value):
                events.append("generate")
                raise RuntimeError("actual failure")
                yield "unreachable"

            def unload(self):
                events.append("unload")

        results = []
        runner = ModelRunner({"test_model": lambda config: FailingSession()})
        report = runner.run(
            ModelConfig(id="test_model"),
            (prompt(), prompt()),
            lambda p, r: results.append(r),
        )
        self.assertEqual(events, ["load", "generate", "generate", "unload"])
        self.assertEqual(report["failed_requests"], 2)
        self.assertTrue(all("actual failure" in result.error for result in results))

    def test_unload_kills_only_owned_process_after_graceful_timeout(self):
        model = GGUFSession(ModelConfig(id="qwen38_27b_gguf"))
        process = MagicMock()
        process.poll.return_value = None
        process.wait.side_effect = [subprocess.TimeoutExpired("owned-server", 15), 0]
        log = io.BytesIO()
        model._process = process
        model._log = log
        model.unload()
        process.terminate.assert_called_once()
        process.kill.assert_called_once()
        self.assertEqual(process.wait.call_count, 2)
        self.assertTrue(log.closed)
        model.unload()
        process.kill.assert_called_once()

    def test_cli_returns_failure_for_completed_run_with_model_error(self):
        config = load_config(ROOT / "experiments/configs/large_models_text.yaml")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "completed.json").write_text('{"status":"finished_with_errors"}')
            pipeline = MagicMock()
            pipeline.run.return_value = (root,)
            with (
                patch("llm_pipeline.__main__.LLMPipeline", return_value=pipeline),
                patch("llm_pipeline.__main__.discover_samples", return_value=(root,)),
                patch("builtins.print"),
            ):
                status = main(
                    [
                        "run",
                        "--config",
                        str(ROOT / "experiments/configs/large_models_text.yaml"),
                        "--samples",
                        str(root),
                        "--models",
                        config.models[0].id,
                        "--limit",
                        "1",
                    ]
                )
        self.assertEqual(status, 1)

    def test_normal_cli_selects_models_and_limits_samples_before_running(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "completed.json").write_text('{"status":"finished"}')
            pipeline = MagicMock()
            pipeline.run.return_value = (root,)
            samples = tuple(root / name for name in ("one", "two", "three"))
            with (
                patch(
                    "llm_pipeline.__main__.LLMPipeline", return_value=pipeline
                ) as construct,
                patch("llm_pipeline.__main__.discover_samples", return_value=samples),
                patch("builtins.print"),
            ):
                status = main(
                    [
                        "run",
                        "--config",
                        str(ROOT / "experiments/configs/large_models_text.yaml"),
                        "--samples",
                        str(root),
                        "--models",
                        "gpt_oss20b_gguf",
                        "qwen38_27b_gguf",
                        "--limit",
                        "2",
                        "--run-id",
                        "selected_run",
                    ]
                )
            selected = construct.call_args.args[0]
            self.assertEqual(
                [model.id for model in selected.models],
                ["qwen38_27b_gguf", "gpt_oss20b_gguf"],
            )
            pipeline.run.assert_called_once_with(
                samples[:2], run_models=True, run_id="selected_run"
            )
            self.assertEqual(status, 0)

    def test_normal_prepare_keeps_all_configured_models_without_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "completed.json").write_text('{"status":"prepared_only"}')
            pipeline = MagicMock()
            pipeline.run.return_value = (root,)
            with (
                patch(
                    "llm_pipeline.__main__.LLMPipeline", return_value=pipeline
                ) as construct,
                patch("llm_pipeline.__main__.discover_samples", return_value=(root,)),
                patch("builtins.print"),
            ):
                status = main(
                    [
                        "prepare",
                        "--config",
                        str(ROOT / "experiments/configs/large_models_image.yaml"),
                        "--samples",
                        str(root),
                    ]
                )
            self.assertEqual(len(construct.call_args.args[0].models), 5)
            pipeline.run.assert_called_once_with((root,), run_models=False, run_id=None)
            self.assertEqual(status, 0)

    def test_normal_validate_and_review_commands_still_use_saved_runs(self):
        root = Path("saved_run")
        reference = Path("reference.yaml")
        output = root / "custom_review.md"
        with (
            patch("llm_pipeline.__main__.validate_saved_run") as validate,
            patch("llm_pipeline.__main__.ReviewExporter") as review,
            patch("llm_pipeline.__main__.LLMPipeline") as construct,
            patch("builtins.print"),
        ):
            self.assertEqual(
                main(["validate", str(root), "--ground-truth", str(reference)]), 0
            )
            validate.assert_called_once_with(root, reference)
            self.assertEqual(main(["review", str(root), "--output", str(output)]), 0)
            review.return_value.export.assert_called_once_with(root, output)
            construct.assert_not_called()


if __name__ == "__main__":
    unittest.main()
