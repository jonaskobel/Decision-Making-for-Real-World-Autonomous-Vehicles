"""Check saved-answer evaluation with hand-computed synthetic outcomes."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd
import yaml

from periodic_model_evaluation import (
    class_metrics, classification_metrics, load_model_evaluation, summarize_repeats,
)


ROOT = Path(__file__).resolve().parents[2]
ACTION_FILE = ROOT / "experiments/actions/readable_actions_v1.yaml"
ACTIONS = ["WAIT", "STOP", "CONTINUE_ROUTE", "CONSIDER_PASSING_LEFT", "CONSIDER_PASSING_RIGHT"]


class ModelEvaluationMetricTests(unittest.TestCase):
    """Exercise denominators and repeat votes independently of the saved corpus."""

    def row(self, truth, prediction, *, model="model_a", output_status="valid", elapsed=1.0,
            sample_key="export_a/scene/sample", repeat=1, expected=5, gt_valid=True):
        """Construct one expected request, including failed or unlabelled attempts."""
        return dict(model=model, model_id=model, sample_key=sample_key,
                    series_key=sample_key.rsplit("/", 1)[0], scene_id="scene", sample_id="sample",
                    truth_action=truth, prediction=prediction, output_status=output_status,
                    gt_valid=gt_valid,
                    correct=bool(gt_valid and output_status == "valid" and prediction == truth),
                    elapsed_s=elapsed, repeat_index=repeat, repeat_count_expected=expected,
                    n_relevant=3, offset_s=0.0)

    def metric_fixture(self):
        """Six requests: two correct, four schema-valid, and an unsupported-class FP."""
        return pd.DataFrame([
            self.row("WAIT", "WAIT", elapsed=1),
            self.row("WAIT", "STOP", elapsed=3),
            self.row("STOP", "STOP", elapsed=5),
            self.row("STOP", None, output_status="missing", elapsed=float("nan")),
            self.row("CONTINUE_ROUTE", None, output_status="invalid", elapsed=999),
            self.row("CONTINUE_ROUTE", "CONSIDER_PASSING_RIGHT", elapsed=7),
        ])

    def test_missing_and_invalid_answers_stay_in_accuracy_denominator(self):
        """Two of six expected answers are correct, not two of four usable answers."""
        metrics = classification_metrics(self.metric_fixture(), ACTIONS).set_index("model").loc["model_a"]
        self.assertAlmostEqual(metrics["accuracy"], 1 / 3)
        self.assertAlmostEqual(metrics["valid_accuracy"], 1 / 2)
        self.assertAlmostEqual(metrics["coverage"], 2 / 3)
        self.assertAlmostEqual(metrics["balanced_accuracy"], 1 / 3)
        self.assertAlmostEqual(metrics["macro_f1"], 7 / 18)

    def test_per_class_metrics_preserve_unsupported_class_and_false_positives(self):
        """No RIGHT reference does not mean a RIGHT prediction can disappear."""
        metrics = class_metrics(self.metric_fixture(), ACTIONS).set_index(["model", "action"])
        wait, stop = metrics.loc["model_a", "WAIT"], metrics.loc["model_a", "STOP"]
        self.assertEqual(wait["support"], 2)
        self.assertEqual((wait["tp"], wait["fp"], wait["fn"]), (1, 0, 1))
        self.assertAlmostEqual(wait["f1"], 2 / 3)
        self.assertAlmostEqual(stop["f1"], 1 / 2)
        right = metrics.loc["model_a", "CONSIDER_PASSING_RIGHT"]
        self.assertEqual(right["support"], 0)
        self.assertEqual(right["fp"], 1)
        self.assertEqual(right["precision"], 0)
        self.assertTrue(pd.isna(right["recall"]))
        self.assertTrue(pd.isna(right["f1"]))
        self.assertEqual(len(metrics), len(ACTIONS))

    def test_invalid_answer_duration_remains_in_all_attempt_latency(self):
        """An invalid measured999-second answer cannot disappear from runtime statistics."""
        metric = classification_metrics(self.metric_fixture(), ACTIONS).iloc[0]
        self.assertEqual(metric["mean_s"], 203)
        self.assertEqual(metric["median_s"], 5)
        self.assertEqual(metric["n_timed"], 5)

    def test_model_with_only_missing_results_is_not_perfect_or_zero_latency(self):
        """No usable model output gives zero coverage and undefined conditional metrics."""
        frame = pd.DataFrame([
            self.row("WAIT", None, output_status="missing", elapsed=float("nan")),
            self.row("STOP", None, output_status="missing", elapsed=float("nan")),
        ])
        metric = classification_metrics(frame, ACTIONS).iloc[0]
        self.assertEqual(metric["accuracy"], 0)
        self.assertEqual(metric["coverage"], 0)
        self.assertTrue(pd.isna(metric["valid_accuracy"]))
        self.assertTrue(pd.isna(metric["mean_s"]))
        self.assertTrue(pd.isna(metric["median_s"]))

    def test_invalid_ground_truth_is_not_in_scoring_denominator(self):
        """A model answer on an unlabelled sample cannot become a correctness target."""
        frame = self.metric_fixture()
        frame.loc[len(frame)] = self.row(None, "WAIT", gt_valid=False, elapsed=float("nan"))
        metric = classification_metrics(frame, ACTIONS).iloc[0]
        self.assertAlmostEqual(metric["accuracy"], 1 / 3)
        no_truth = pd.DataFrame([self.row(None, "WAIT", gt_valid=False)])
        metric = classification_metrics(no_truth, ACTIONS).iloc[0]
        self.assertTrue(pd.isna(metric["accuracy"]))
        self.assertTrue(pd.isna(metric["balanced_accuracy"]))
        self.assertTrue(pd.isna(metric["macro_f1"]))

    def test_models_have_separate_denominators(self):
        """The second model's missing attempt must not change the first model's score."""
        frame = pd.concat([self.metric_fixture(), pd.DataFrame([
            self.row("WAIT", None, model="model_b", output_status="missing", elapsed=float("nan"))])],
            ignore_index=True)
        metrics = classification_metrics(frame, ACTIONS).set_index("model")
        self.assertAlmostEqual(metrics.loc["model_a", "accuracy"], 1 / 3)
        self.assertEqual(metrics.loc["model_b", "accuracy"], 0)

    def repeats(self, predictions, *, truth="STOP", key="export_a/scene/sample", expected=5):
        """Build explicit request slots, including missing outputs, for one sample/model."""
        return pd.DataFrame([
            self.row(truth, prediction, sample_key=key, repeat=i + 1, expected=expected,
                     output_status="valid" if prediction else "missing",
                     elapsed=1 if prediction else float("nan"))
            for i, prediction in enumerate(predictions)
        ])

    def test_three_of_five_vote_without_using_ground_truth(self):
        """The majority WAIT wins even when the reference is STOP and minority is correct."""
        summary = summarize_repeats(self.repeats(["WAIT", "WAIT", "WAIT", "STOP", "STOP"])).iloc[0]
        self.assertEqual(summary["vote_prediction"], "WAIT")
        self.assertEqual(summary["n_expected"], 5)
        self.assertEqual(summary["n_valid"], 5)
        self.assertEqual(summary["n_unique"], 2)
        self.assertAlmostEqual(summary["agreement_fraction"], 3 / 5)
        self.assertAlmostEqual(summary["mean_correct"], 2 / 5)
        self.assertFalse(summary["unanimous"])

    def test_tied_vote_does_not_pick_first_action_or_ground_truth(self):
        """Two versus two with one missing answer is an explicit unresolved vote."""
        summary = summarize_repeats(self.repeats(["WAIT", "WAIT", "STOP", "STOP", None])).iloc[0]
        self.assertEqual(summary["vote_prediction"], "NO_MAJORITY")
        self.assertEqual(summary["n_valid"], 4)
        self.assertEqual(summary["n_expected"], 5)
        self.assertAlmostEqual(summary["agreement_fraction"], 2 / 5)
        self.assertFalse(summary["unanimous"])

    def test_two_valid_agreeing_of_five_do_not_form_majority_or_unanimity(self):
        """Missing attempts cannot inflate agreement from40% to100%."""
        summary = summarize_repeats(self.repeats(["WAIT", "WAIT", None, None, None])).iloc[0]
        self.assertEqual(summary["vote_prediction"], "NO_MAJORITY")
        self.assertAlmostEqual(summary["agreement_fraction"], 2 / 5)
        self.assertFalse(summary["unanimous"])

    def test_all_five_equal_are_unanimous(self):
        """Unanimity requires all expected attempts to be present, valid, and equal."""
        summary = summarize_repeats(self.repeats(["STOP"] * 5)).iloc[0]
        self.assertEqual(summary["vote_prediction"], "STOP")
        self.assertTrue(summary["unanimous"])
        self.assertEqual(summary["agreement_fraction"], 1)
        self.assertEqual(summary["mean_correct"], 1)

    def test_equal_sample_ids_in_different_exports_are_not_merged(self):
        """Export identity protects independent saved copies with identical local sample IDs."""
        frame = pd.concat([
            self.repeats(["WAIT"] * 5, key="export_a/scene/sample"),
            self.repeats(["STOP"] * 5, key="export_b/scene/sample"),
        ], ignore_index=True)
        result = summarize_repeats(frame).set_index("sample_key")
        self.assertEqual(len(result), 2)
        self.assertEqual(result.loc["export_a/scene/sample", "vote_prediction"], "WAIT")
        self.assertEqual(result.loc["export_b/scene/sample", "vote_prediction"], "STOP")

    def test_sparse_repeat_table_keeps_expected_accuracy_denominator(self):
        """Two correct observed attempts out of five slots mean40%, not100% or two-thirds."""
        for predictions in [["STOP", "STOP"], ["STOP", "STOP", "WAIT"]]:
            with self.subTest(predictions=predictions):
                frame = self.repeats(predictions, truth="STOP", expected=5)
                result = summarize_repeats(frame).iloc[0]
                self.assertEqual(result["n_expected"], 5)
                self.assertEqual(result["vote_prediction"], "NO_MAJORITY")
                self.assertAlmostEqual(result["mean_correct"], 2 / 5)
                self.assertFalse(result["unanimous"])

    def test_unknown_truth_keeps_repeat_accuracy_unknown_but_vote_independent(self):
        """No reference label allows a vote, but cannot provide correctness evidence."""
        frame = self.repeats(["WAIT"] * 5, truth=None)
        frame["gt_valid"] = False
        frame["correct"] = pd.array([pd.NA] * 5, dtype="boolean")
        result = summarize_repeats(frame).iloc[0]
        self.assertEqual(result["vote_prediction"], "WAIT")
        self.assertTrue(pd.isna(result["mean_correct"]))


class SavedAnswerLoadingTests(unittest.TestCase):
    """Use tiny local run files to verify the current-label and saved-output boundary."""

    def setUp(self):
        """Create a complete synthetic single-sample request without model inference."""
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "export" / "scene" / "sample_x"
        self.directory.mkdir(parents=True)
        self.schema = yaml.safe_load(ACTION_FILE.read_text(encoding="utf-8"))["response_schema"]
        self.timestamp = 1_757_406_951_191_714_524
        self.sample_data = {"scene": {"decision_time_ns": str(self.timestamp), "objects": []},
                            "camera": {}, "quality": {}}
        self.manifest = {"sample_id": "sample_x", "scene_id": "scene"}
        self.write_json(self.directory / "sample_data.json", self.sample_data)
        self.write_json(self.directory / "manifest.json", self.manifest)
        self.write_yaml(self.directory / "ground_truth.yaml", {
            "schema_version": "1.0", "sample_id": "sample_x", "action_set": "readable_actions_v1",
            "status": "complete", "description": "Current independent synthetic reference",
            "expected": {"action": "STOP"},
        })
        self.frame = pd.DataFrame([dict(
            sample_dir=str(self.directory), sample_key="export/scene/sample_x", sample_id="sample_x",
            scene_id="scene", series_key="export/scene", decision_time_ns=self.timestamp,
            action="STOP", ground_truth_status="complete", n_relevant=0, offset_s=0.0,
        )])
        self.run = self.add_run("experiment", 1)

    def write_json(self, path, document):
        """Write independent fixture JSON matching the persisted public format."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

    def write_yaml(self, path, document):
        """Write a fixture annotation; never access actual sample labels."""
        path.write_text(yaml.safe_dump(document), encoding="utf-8")

    def add_run(self, experiment, repeat, *, n_runs=1):
        """Prepare one frozen run and response, with an intentionally stale validation file."""
        run = self.directory / "llm_runs" / f"{experiment}_rep{repeat:03}"
        variant = run / "prompts" / "readable_scene_single_line"
        result = run / "models" / "model_a" / "readable_scene_single_line"
        variant.mkdir(parents=True)
        result.mkdir(parents=True)
        self.write_json(run / "sample_data.json", self.sample_data)
        self.write_json(run / "source_manifest.json", self.manifest)
        self.write_json(run / "prepared.json", {
            "sample_id": "sample_x", "run_id": run.name,
            "models": [{"id": "model_a"}],
            "variants": [{"id": "readable_scene_single_line", "action_set": "readable_actions_v1"}],
        })
        self.write_json(run / "repeat_context.json", {
            "experiment_id": experiment, "sample_id": "sample_x", "scene_id": "scene",
            "decision_time_ns": self.timestamp, "repeat_index": repeat, "n_runs": n_runs,
        })
        text = "SYNTHETIC FROZEN PROMPT: respond with the action."
        (variant / "prompt.txt").write_text(text, encoding="utf-8")
        bound_data = deepcopy(self.sample_data)
        bound_data["camera"]["attached_to_prompt"] = False
        self.write_json(variant / "provenance.json", {
            "action_set": "readable_actions_v1", "include_image": False, "image_sha256": None,
            "prompt_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "sample_data_sha256": hashlib.sha256(json.dumps(bound_data, ensure_ascii=False,
                indent=2, allow_nan=False).encode()).hexdigest(),
        })
        self.write_json(variant / "response_schema.json", self.schema)
        self.write_yaml(run / "ground_truth.yaml", {
            "schema_version": "1.0", "sample_id": "sample_x", "action_set": "readable_actions_v1",
            "status": "draft", "description": "", "expected": {"action": None},
        })
        self.write_json(result / "result.json", {
            "model_id": "synthetic/model", "status": "ok", "raw_text": '{"action":"STOP"}',
            "elapsed_s": 2.5, "error": None,
        })
        self.write_json(result / "validation.json", {
            "output_schema_valid": True, "parsed_output": {"action": "WAIT"},
            "ground_truth_status": "draft", "comparison": [],
        })
        return run

    def evaluate(self, **kwargs):
        """Invoke the actual read-only loader over this temporary fixture."""
        return load_model_evaluation(self.frame, ACTION_FILE, **kwargs)

    def result_path(self):
        """Return the single synthetic generation's persisted result location."""
        return self.run / "models/model_a/readable_scene_single_line/result.json"

    def test_current_ground_truth_and_raw_response_replace_stale_validation(self):
        """Saved draft comparisons and a fake parsed WAIT must not override current STOP."""
        before = {p: p.read_bytes() for p in self.directory.rglob("*") if p.is_file()}
        tables = self.evaluate()
        request = tables["requests"].iloc[0]
        self.assertEqual(request["truth_action"], "STOP")
        self.assertEqual(request["prediction"], "STOP")
        self.assertEqual(request["output_status"], "valid")
        self.assertTrue(request["correct"])
        self.assertEqual(request["saved_gt_status"], "draft")
        self.assertEqual(request["decision_time_ns"], self.timestamp)
        after = {p: p.read_bytes() for p in self.directory.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_missing_result_keeps_expected_request_and_unknown_elapsed(self):
        """A prepared attempt without result is represented rather than silently dropped."""
        self.result_path().unlink()
        request = self.evaluate()["requests"].iloc[0]
        self.assertEqual(request["output_status"], "missing")
        self.assertTrue(pd.isna(request["prediction"]))
        self.assertFalse(request["correct"])
        self.assertTrue(pd.isna(request["elapsed_s"]))

    def test_malformed_output_and_generation_error_are_not_scored_as_valid_actions(self):
        """Partial JSON and even valid JSON from failed generation stay unusable."""
        for raw, status, expected_status in [
            ('{"action":', "ok", "invalid"),
            ('{"action":"STOP"}', "error", "error"),
            ('{"action":"WAIT","extra":true}', "ok", "invalid"),
            ('```json\n{"action":"STOP"}\n```', "ok", "invalid"),
        ]:
            with self.subTest(expected=expected_status, raw=raw):
                self.write_json(self.result_path(), {
                    "model_id": "synthetic/model", "status": status, "raw_text": raw,
                    "elapsed_s": 1.5, "error": "synthetic failure" if status == "error" else None,
                })
                request = self.evaluate()["requests"].iloc[0]
                self.assertEqual(request["output_status"], expected_status)
                self.assertTrue(pd.isna(request["prediction"]))
                self.assertFalse(request["correct"])

    def test_wrong_sample_and_one_nanosecond_wrong_context_are_incompatible(self):
        """A response cannot be matched to a nearby timestamp or another sample identity."""
        path = self.run / "repeat_context.json"
        original = json.loads(path.read_text(encoding="utf-8"))
        for field, changed in [("sample_id", "other_sample"), ("decision_time_ns", self.timestamp + 1)]:
            with self.subTest(field=field):
                document = dict(original, **{field: changed})
                self.write_json(path, document)
                request = self.evaluate()["requests"].iloc[0]
                self.assertEqual(request["output_status"], "incompatible")
                self.assertTrue(pd.isna(request["prediction"]))
                self.assertFalse(request["correct"])
        self.write_json(path, original)

    def test_changed_prompt_hash_or_action_contract_is_incompatible(self):
        """Saved prompt bytes and the reference action set remain part of the match."""
        path = self.run / "prompts/readable_scene_single_line/provenance.json"
        original = json.loads(path.read_text(encoding="utf-8"))
        for field, changed in [("prompt_sha256", "bad-hash"), ("action_set", "another_contract")]:
            with self.subTest(field=field):
                self.write_json(path, dict(original, **{field: changed}))
                request = self.evaluate()["requests"].iloc[0]
                self.assertEqual(request["output_status"], "incompatible")
                self.assertTrue(pd.isna(request["prediction"]))
        self.write_json(path, original)

    def test_multiple_experiments_require_explicit_selection(self):
        """A newer directory must not silently replace the intended experimental cohort."""
        self.add_run("other_experiment", 1)
        with self.assertRaises(ValueError):
            self.evaluate()
        requests = self.evaluate(experiment_id="experiment")["requests"]
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests.iloc[0]["experiment_id"], "experiment")

    def test_missing_repeat_root_remains_an_expected_attempt(self):
        """One saved repeat out of two declared repeats must yield a missing second row."""
        context_path = self.run / "repeat_context.json"
        context = json.loads(context_path.read_text(encoding="utf-8"))
        context["n_runs"] = 2
        self.write_json(context_path, context)
        requests = self.evaluate()["requests"].sort_values("repeat_index")
        self.assertEqual(requests["repeat_index"].tolist(), [1, 2])
        self.assertEqual(requests["output_status"].tolist(), ["valid", "missing"])
        self.assertEqual(requests["correct"].tolist(), [True, False])
        metrics = classification_metrics(requests, ACTIONS).iloc[0]
        self.assertEqual(metrics["accuracy"], 0.5)

    def test_unknown_or_invalid_runtime_never_becomes_zero(self):
        """Elapsed time is optional measurement; booleans, negative values, strings remain unknown."""
        for duration in [None, -1, "2.5", True]:
            with self.subTest(duration=duration):
                self.write_json(self.result_path(), {
                    "model_id": "synthetic/model", "status": "ok", "raw_text": '{"action":"STOP"}',
                    "elapsed_s": duration, "error": None,
                })
                requests = self.evaluate()["requests"]
                self.assertEqual(requests.iloc[0]["output_status"], "valid")
                self.assertTrue(pd.isna(requests.iloc[0]["elapsed_s"]))
                self.assertEqual(classification_metrics(requests, ACTIONS).iloc[0]["n_timed"], 0)

    def test_changed_frozen_image_bytes_are_incompatible_despite_unchanged_metadata(self):
        """A matching image hash string alone cannot validate corrupted frozen image bytes."""
        camera_bytes = b"SYNTHETIC_FROZEN_IMAGE_BYTES"
        digest = hashlib.sha256(camera_bytes).hexdigest()
        (self.directory / "camera.jpg").write_bytes(camera_bytes)
        frozen_image = self.run / "camera.jpg"
        frozen_image.write_bytes(camera_bytes)
        self.frame["image_sha256"] = digest
        prepared_path = self.run / "prepared.json"
        prepared = json.loads(prepared_path.read_text(encoding="utf-8"))
        prepared["variants"][0]["include_image"] = True
        self.write_json(prepared_path, prepared)
        provenance_path = self.run / "prompts/readable_scene_single_line/provenance.json"
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        bound_data = deepcopy(self.sample_data)
        bound_data["camera"]["attached_to_prompt"] = True
        provenance.update(include_image=True, image_sha256=digest,
                          sample_data_sha256=hashlib.sha256(json.dumps(bound_data,
                              ensure_ascii=False, indent=2, allow_nan=False).encode()).hexdigest())
        self.write_json(provenance_path, provenance)
        self.assertEqual(self.evaluate()["requests"].iloc[0]["output_status"], "valid")
        frozen_image.write_bytes(b"CORRUPTED_IMAGE_BYTES")
        request = self.evaluate()["requests"].iloc[0]
        self.assertEqual(request["output_status"], "incompatible")
        self.assertTrue(pd.isna(request["prediction"]))
        self.assertFalse(request["correct"])


if __name__ == "__main__":
    unittest.main()
