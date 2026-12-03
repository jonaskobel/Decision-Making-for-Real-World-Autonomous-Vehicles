"""Text-only repeat runner contracts, using temporary exports and fake models."""

from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
for directory in (PROJECT_ROOT, PROJECT_ROOT / "src"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from llm_pipeline.config import load_config
from llm_pipeline.inference.registry import MLXSession
from llm_pipeline.types import PreparedPrompt
from runs import run_001, run_002_text_only as runner

CONFIG = (
    PROJECT_ROOT / "experiments/configs/readable_actions_single_line_text_only_v1.yaml"
)
BASELINE = PROJECT_ROOT / "experiments/configs/readable_actions_single_line_v1.yaml"


def create_sample(root: Path, scene_id: str, sample_id: str, time_ns: int) -> Path:
    """Write one minimal valid export with an intentionally undecodable camera."""
    directory = root / scene_id / sample_id
    directory.mkdir(parents=True)
    scene = {
        "schema_version": "1.0",
        "decision_time_ns": str(time_ns),
        "route": dict.fromkeys((
            "direction", "number_of_total_lanes",
            "number_of_lanes_in_same_direction", "left_lane_available",
        )),
        "left_lane": dict.fromkeys((
            "same_direction", "legal_for_ego", "clear_to_stop_line",
            "rear_gap_safe", "predicted_conflict",
        )),
        "ego": {"speed_mps": 0.0, "gear": None},
        "objects": [],
        "traffic_signal": {
            "state": None,
            "distance_to_stop_line_m": None,
            "planner_reference_distance_m": None,
            "planner_reference": None,
            "observations": [],
            "associated_with_ego": False,
        },
        "intersection": {
            "present": None, "distance_m": None,
            "planner_geometry_available": False,
        },
        "ego_waiting": {
            "time_waiting_in_seconds": None,
            "duration_is_lower_bound": True,
            "blocking_object_id": None,
            "blocking_object_ids": [],
            "causal_relationship": "not_established",
        },
        "analysis": {
            "corridor_source": None,
            "distance_reference": "ego_pose_reference_to_object_center_xy",
            "blocking_definition": "bounding_rectangle_overlaps_reference_corridor",
            "conflict_definition": "possible_time_aligned_bounding_circle_overlap",
            "horizon_s": 5.0,
            "map_available": False,
        },
    }
    manifest = {
        "sample_id": sample_id,
        "scene_id": scene_id,
        "camera": {"status": "available"},
    }
    (directory / "scene.json").write_text(json.dumps(scene), encoding="utf-8")
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (directory / "camera.jpg").write_bytes(b"not an image; never read me")
    (directory / "ground_truth.yaml").write_text(
        f"schema_version: '1.0'\nsample_id: {sample_id}\n"
        "action_set: readable_actions_v1\nstatus: complete\n"
        "description: Human reference, excluded from model input.\n"
        "expected:\n  action: WAIT\n",
        encoding="utf-8",
    )
    return directory


class TextOnlyRunnerTests(unittest.TestCase):
    """Check selection, unchanged generation settings and the text-only invariant."""

    def test_default_cli_selects_text_only_folder_and_five_repeats(self):
        selected = (Path("chosen_sample"),)
        outputs = (Path("saved_run"),)
        with (
            patch.object(runner, "discover_samples", return_value=selected) as discover,
            patch.object(runner, "run_samples", return_value=outputs) as run,
            patch("builtins.print"),
        ):
            self.assertEqual(runner.main([]), outputs)
        self.assertEqual(
            [Path(path).resolve() for path in discover.call_args.args[0]],
            [PROJECT_ROOT / "samples/samples_profile_periodic_text_only"],
        )
        self.assertEqual(run.call_args.args[0], selected)
        self.assertEqual(run.call_args.args[1], load_config(CONFIG))
        self.assertEqual(run.call_args.kwargs["n_runs"], 5)
        self.assertIsNone(run.call_args.kwargs["run_id"])

    def test_cli_overrides_are_forwarded(self):
        with (
            patch.object(runner, "discover_samples", return_value=(Path("sample"),)) as discover,
            patch.object(runner, "run_samples", return_value=()) as run,
        ):
            runner.main([
                "--sample", "scene_a", "scene_b", "--models", str(CONFIG),
                "--n-runs", "2", "--run-id", "text_only_test",
            ])
        self.assertEqual(discover.call_args.args[0], [Path("scene_a"), Path("scene_b")])
        self.assertEqual(run.call_args.kwargs["n_runs"], 2)
        self.assertEqual(run.call_args.kwargs["run_id"], "text_only_test")

    def test_camera_config_is_rejected_before_outputs_or_model_loading(self):
        with (
            patch.object(runner, "run_samples") as run,
            patch("sys.stderr"),
            self.assertRaises(SystemExit) as error,
        ):
            runner.main(["--config", str(BASELINE)])
        self.assertEqual(error.exception.code, 2)
        run.assert_not_called()

    def test_nonpositive_repeats_are_rejected_before_run(self):
        with (
            patch.object(runner, "run_samples") as run,
            patch("sys.stderr"),
            self.assertRaises(SystemExit) as error,
        ):
            runner.main(["--n-runs", "0"])
        self.assertEqual(error.exception.code, 2)
        run.assert_not_called()

    def test_config_differs_only_by_image_attachment(self):
        baseline, text_only = load_config(BASELINE), load_config(CONFIG)
        self.assertEqual(text_only.resources, baseline.resources)
        self.assertEqual(text_only.models, baseline.models)
        self.assertEqual([model.id for model in text_only.models], ["qwen35_9b", "gemma4_12b"])
        self.assertEqual(len(text_only.variants), len(baseline.variants))
        for before, after in zip(baseline.variants, text_only.variants):
            self.assertTrue(before.include_image)
            self.assertFalse(after.include_image)
            self.assertEqual(asdict(after), dict(asdict(before), include_image=False))

    def test_five_repeats_per_model_and_scene_without_any_camera_read(self):
        config = load_config(CONFIG)
        events, seen_prompts = [], []
        active = set()

        class Session:
            def __init__(self, model):
                self.model_id = model.id

            def load(self):
                if active:
                    raise AssertionError("Another model remains loaded")
                active.add(self.model_id)
                events.append(("load", self.model_id))

            def generate(self, prompt):
                if active != {self.model_id} or prompt.image is not None:
                    raise AssertionError("Wrong lifecycle or a camera reached the model")
                events.append(("generate", self.model_id, prompt.sample_id))
                seen_prompts.append(prompt)
                yield '{"action":"WAIT"}'

            def unload(self):
                events.append(("unload", self.model_id))
                active.remove(self.model_id)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            earlier = create_sample(root, "scene_a", "sample_z", 1)
            later = create_sample(root, "scene_a", "sample_a", 2)
            other = create_sample(root, "scene_b", "sample_b", 3)
            originals = {
                path: (path / "ground_truth.yaml").read_text()
                for path in (earlier, later, other)
            }
            with (
                patch.object(Path, "read_bytes", side_effect=AssertionError("Binary image read")),
                patch("PIL.Image.open", side_effect=AssertionError("Image decoding")),
            ):
                outputs = run_001.run_samples(
                    (other, later, earlier), config, n_runs=5, run_id="text_only",
                    factories={model.id: Session for model in config.models},
                )
            self.assertEqual(len(outputs), 15)
            expected = []
            for sample_ids in (("sample_z", "sample_a"), ("sample_b",)):
                for model in config.models:
                    expected.append(("load", model.id))
                    expected.extend(
                        ("generate", model.id, sample_id)
                        for _ in range(5) for sample_id in sample_ids
                    )
                    expected.append(("unload", model.id))
            self.assertEqual(events, expected)
            self.assertFalse(active)
            self.assertEqual(Counter(prompt.sample_id for prompt in seen_prompts), {
                "sample_z": 10, "sample_a": 10, "sample_b": 10,
            })
            for sample_id in ("sample_z", "sample_a", "sample_b"):
                texts = {prompt.text for prompt in seen_prompts if prompt.sample_id == sample_id}
                self.assertEqual(len(texts), 1)
                self.assertIn("No front image is attached", next(iter(texts)))
            for output in outputs:
                self.assertFalse((output / "camera.jpg").exists())
                context = json.loads((output / "repeat_context.json").read_text())
                self.assertEqual(context["n_runs"], 5)
                completed = json.loads((output / "completed.json").read_text())
                self.assertEqual(completed["status"], "finished")
                provenance = json.loads(next((output / "prompts").glob("*/provenance.json")).read_text())
                self.assertFalse(provenance["include_image"])
                self.assertIsNone(provenance["image_sha256"])
                self.assertEqual(len(list((output / "models").glob("*/*/result.json"))), 2)
            for sample, original in originals.items():
                self.assertEqual((sample / "ground_truth.yaml").read_text(), original)

    def test_failed_model_load_still_unloads(self):
        events = []

        class BrokenSession:
            def __init__(self, config):
                self.model_id = config.id

            def load(self):
                events.append("load")
                raise RuntimeError("synthetic load failure")

            def unload(self):
                events.append("unload")

        config = load_config(CONFIG)
        with tempfile.TemporaryDirectory() as temporary:
            sample = create_sample(Path(temporary), "scene_a", "sample_a", 1)
            with self.assertRaisesRegex(RuntimeError, "synthetic load failure"):
                run_001.run_samples(
                    (sample,), config, n_runs=5, run_id="load_failure",
                    factories={model.id: BrokenSession for model in config.models},
                )
            self.assertFalse(list(sample.glob("llm_runs/*/completed.json")))
        self.assertEqual(events, ["load", "unload"])

    def test_model_adapter_omits_images_for_text_only_request(self):
        received = []

        class Wrapper:
            model_id = "synthetic_weights"

            def generate(self, text, *, options):
                received.append((text, options))
                yield '{"action":"WAIT"}'

            def unload(self):
                pass

        model = load_config(CONFIG).models[0]
        session = MLXSession(model, Wrapper, lambda **settings: settings)
        session.load()
        try:
            prompt = PreparedPrompt("sample_a", "text_only", "scene facts", None, {}, {})
            with patch("PIL.Image.open", side_effect=AssertionError("Image decoding")):
                self.assertEqual(list(session.generate(prompt)), ['{"action":"WAIT"}'])
        finally:
            session.unload()
        self.assertEqual(received[0][0], "scene facts")
        self.assertEqual(received[0][1]["max_tokens"], model.max_tokens)


if __name__ == "__main__":
    unittest.main()
