"""Public scene-preview runners export prompts without starting model inference."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
from io import StringIO
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from llm_pipeline_old.sample_loader import SampleLoader
from scenes import PipelineConfig, ScenePipeline
from scenes.extraction.registry import ExtractorRegistry
from scenes.tests.fixtures import SyntheticExtractor, camera_message, recording
from scenes.tests.test_timestamp_sampling import ControlledReader

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RUNNER_PATH = PROJECT_ROOT / "runs" / "scene_prompt_preview.py"
ORIGIN = 10_000_000_000
SECOND = 1_000_000_000
EXPERIMENTS = ("compact_history", "balanced_objects", "structured_history")


def load_preview_runner():
    """Load the repository runner without requiring runs to be an installed package."""
    name = "scene_prompt_preview_under_test"
    specification = importlib.util.spec_from_file_location(name, RUNNER_PATH)
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    specification.loader.exec_module(module)
    return module


class ScenePromptPreviewTests(unittest.TestCase):
    """Run real pipeline, writer, loader and prompt construction on causal fixtures."""

    @classmethod
    def setUpClass(cls):
        """Load the explicit shared entry point once."""
        cls.runner = load_preview_runner()

    def setUp(self):
        """Create independent source provenance; no real recordings are modified."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / "fixture.mcap"
        self.source.write_bytes(b"synthetic recording provenance")
        self.messages = []
        self.readers = []

    def pipeline(self, config, *args, **kwargs):
        """Keep the profile and real services while substituting typed fixture input."""
        kwargs["registry"] = ExtractorRegistry((SyntheticExtractor(),))
        pipeline = ScenePipeline(config, *args, **kwargs)
        if not self.messages:
            self.messages = list(recording(8, config.camera_topic))
            side = config.side_camera_topics["front_left"]
            self.messages.extend(
                camera_message(ORIGIN + index * 100_000_000, side)
                for index in range(81)
            )
            self.messages.sort(key=lambda message: message.received_ns)
        return pipeline

    def reader(self, source):
        """Create a fresh chronological cursor for each public replay."""
        reader = ControlledReader(source, self.messages)
        self.readers.append(reader)
        return reader

    @contextmanager
    def controlled_execution(self):
        """Replace only input extraction and guard lazy model creation."""
        with (
            patch.object(self.runner, "ScenePipeline", side_effect=self.pipeline),
            patch(
                "scene_pipeline.pipeline.BagReader",
                side_effect=self.reader,
            ),
            patch.object(
                self.runner,
                "BagReader",
                side_effect=self.reader,
            ),
            patch(
                "llm_pipeline.inference.registry.default_models",
                side_effect=AssertionError("Preview must not request model factories"),
            ),
        ):
            yield

    def invoke(self, experiment, output, *clock_arguments):
        """Call a public preview with explicit source and fresh output."""
        arguments = [
            "--bag",
            str(self.source),
            "--output",
            str(output),
            "--no-plots",
            *clock_arguments,
        ]
        stream = StringIO()
        with self.controlled_execution(), redirect_stdout(stream):
            result = self.runner.main(experiment, arguments)
        return Path(result).resolve(), stream.getvalue()

    def read_preview(self, directory):
        """Load the public preview index and its sample, resolving relative paths."""
        index = json.loads((directory / "preview.json").read_text())
        sample_path = Path(index["sample_directory"])
        if not sample_path.is_absolute():
            sample_path = directory / sample_path
        return index, SampleLoader().load(sample_path)

    def test_all_three_experiments_export_inspectable_prompts_without_models(self):
        """A timestamp run has readable artifacts, bound references and no annotation."""
        target = ORIGIN + 7 * SECOND
        for experiment in EXPERIMENTS:
            with self.subTest(experiment=experiment):
                output = self.root / experiment
                directory, stdout = self.invoke(
                    experiment,
                    output,
                    "--timestamp-ns",
                    str(target),
                )
                self.assertEqual(directory, output)
                self.assertTrue((directory / "prompt.txt").is_file())
                self.assertTrue((directory / "response_schema.json").is_file())
                self.assertTrue((directory / "prompt_provenance.json").is_file())
                index, sample = self.read_preview(directory)
                prompt = (directory / "prompt.txt").read_text()
                self.assertIn(prompt, stdout)
                self.assertEqual(index["experiment"], experiment)
                self.assertEqual(index["scene_id"], "scene2.1")
                self.assertEqual(index["models_executed"], 0)
                self.assertEqual(str(index["decision_time_ns"]), str(target))
                self.assertEqual(sample.data.scene["decision_time_ns"], str(target))
                self.assertEqual(
                    sample.manifest["config"]["observation_duration_s"], 5.0
                )
                self.assertTrue(sample.images["front"].is_file())
                self.assertTrue(sample.images["front_left"].is_file())
                expected_template = {
                    "compact_history": "compact_history_v1",
                    "balanced_objects": "compact_context_v1",
                    "structured_history": "structured_history_v1",
                }[experiment]
                provenance = json.loads(
                    (directory / "prompt_provenance.json").read_text()
                )
                self.assertEqual(provenance["template"], expected_template)
                self.assertEqual(provenance["action_set"], "context_maneuvers_v1")
                policy = sample.manifest["config"]["analysis"]["selection_policy"]
                self.assertEqual(
                    policy, "legacy" if experiment == "compact_history" else "balanced"
                )
                self.assertEqual(
                    index["history_in_prompt"], experiment != "balanced_objects"
                )
                schema = json.loads((directory / "response_schema.json").read_text())
                allowed = schema["properties"]["supporting_object_ids"]["items"]["enum"]
                self.assertEqual(allowed, list(sample.data.object_ids))
                self.assertNotIn("Police car on the right", prompt)
                self.assertFalse(list(directory.rglob("ground_truth.yaml")))
                self.assertFalse(list(directory.rglob("llm_runs")))
        self.assertTrue(self.readers)
        self.assertTrue(all(reader.closed for reader in self.readers))

    def test_default_uses_a_confirmed_five_second_observation_for_each_profile(self):
        """Selection-only changes do not alter the scenario's trigger confirmation."""
        decisions = []
        for experiment in EXPERIMENTS:
            output, _ = self.invoke(experiment, self.root / (experiment + "-default"))
            index, loaded = self.read_preview(output)
            decisions.append(str(index["decision_time_ns"]))
            start = int(loaded.manifest["trigger_time_ns"])
            confirmation = int(loaded.manifest["confirmation_time_ns"])
            self.assertEqual(confirmation - start, 5 * SECOND)
            self.assertEqual(confirmation, ORIGIN + 6 * SECOND)
        self.assertEqual(len(set(decisions)), 1)

    def test_existing_output_is_rejected_without_changing_existing_files(self):
        """A preview cannot reuse an explicit completed or user-owned directory."""
        output = self.root / "existing"
        output.mkdir()
        sentinel = output / "keep.txt"
        sentinel.write_text("existing user result")
        with self.assertRaises(FileExistsError):
            self.invoke(
                "compact_history", output, "--timestamp-ns", str(ORIGIN + SECOND)
            )
        self.assertEqual(sentinel.read_text(), "existing user result")
        self.assertEqual(list(output.iterdir()), [sentinel])

    def test_two_clock_options_cannot_be_combined(self):
        """Explicit decision time and relative offset are mutually exclusive."""
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            self.invoke(
                "compact_history",
                self.root / "bad-clock",
                "--timestamp-ns",
                str(ORIGIN),
                "--offset-s",
                "2",
            )
        self.assertEqual(error.exception.code, 2)

    def test_offset_uses_the_primary_clock_not_an_earlier_side_camera(self):
        """The same relative offset selects the same frame as ordinary sampling."""
        config = PipelineConfig()
        self.messages = list(recording(8, config.camera_topic))
        self.messages.append(
            camera_message(
                ORIGIN - SECOND,
                config.side_camera_topics["front_left"],
            )
        )
        self.messages.sort(key=lambda message: message.received_ns)
        directory, _ = self.invoke(
            "compact_history", self.root / "offset", "--offset-s", "7"
        )
        index, sample = self.read_preview(directory)
        self.assertEqual(index["decision_time_ns"], str(ORIGIN + 7 * SECOND))
        self.assertEqual(
            sample.data.scene["decision_time_ns"], str(ORIGIN + 7 * SECOND)
        )
        self.assertTrue(all(reader.closed for reader in self.readers))

    def test_invalid_clock_values_are_rejected_before_any_replay(self):
        """Invalid intervals cannot silently become a nearby valid decision time."""
        clocks = (
            ("--offset-s", "-1"),
            ("--offset-s", "nan"),
            ("--offset-s", "inf"),
            ("--offset-s", "0.0000000001"),
            ("--timestamp-ns", "-1"),
        )
        for clock in clocks:
            with self.subTest(clock=clock), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as error:
                    self.invoke("compact_history", self.root / "invalid-clock", *clock)
                self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.readers, [])

    def test_missing_required_front_image_does_not_create_a_preview(self):
        """A side-less source is valid, but the required front image remains required."""
        self.messages = list(recording(8))
        output = self.root / "missing-front"
        with self.assertRaises(ValueError):
            self.invoke(
                "compact_history", output, "--timestamp-ns", str(ORIGIN + 7 * SECOND)
            )
        self.assertFalse(output.exists())

    def test_missing_recording_remains_an_explicit_input_error(self):
        """A nonexistent file is not replaced by unrelated fallback scene data."""
        with self.assertRaises((FileNotFoundError, ValueError)):
            self.runner.main(
                "compact_history",
                [
                    "--bag",
                    str(self.root / "missing.mcap"),
                    "--output",
                    str(self.root / "missing-output"),
                    "--no-plots",
                ],
            )

    def test_wrappers_offer_help_from_an_unrelated_working_directory(self):
        """Each requested scene_run script is directly executable outside the repo."""
        names = (
            "scene_run_compact_history.py",
            "scene_run_balanced_objects.py",
            "scene_run_structured_history.py",
        )
        for filename in names:
            with self.subTest(filename=filename):
                result = subprocess.run(
                    [sys.executable, str(PROJECT_ROOT / "runs" / filename), "--help"],
                    cwd=self.root,
                    text=True,
                    capture_output=True,
                    timeout=20,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("--timestamp-ns", result.stdout)
                self.assertIn("--offset-s", result.stdout)


if __name__ == "__main__":
    unittest.main()
