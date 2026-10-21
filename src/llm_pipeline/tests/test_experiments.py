"""Behavior tests for relevant-only prompts, experiment persistence and validation."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from scene_pipeline import ScenePipeline, PipelineConfig, SceneSource, SampleWriter
from scene_pipeline.config import StoppedVehicleConfig
from scene_pipeline.extraction.registry import ExtractorRegistry
from scene_pipeline.output.data import build_sample_data
from scene_pipeline.tests.fixtures import SyntheticExtractor, recording
from llm_pipeline.config import load_config, ModelConfig, VariantConfig
from llm_pipeline.inference.runner import ModelRunner
from llm_pipeline.inference.registry import MLXSession
from llm_pipeline.pipeline import LLMPipeline, validate_saved_run
from llm_pipeline.prompting.builder import PromptBuilder
from llm_pipeline.prompting.formatting import response_schema
from llm_pipeline.prompting.loaders import ActionSetLoader
from llm_pipeline.prompting.manager import TemplateManager
from llm_pipeline.review import ReviewExporter
from llm_pipeline.sample_loader import SampleLoader, discover_samples
from llm_pipeline.types import Template, ModelResult
from llm_pipeline.validation import annotation_draft, compare_output


RESOURCES = Path(__file__).resolve().parents[3] / "experiments"


def answer() -> str:
    """Produce a contract-valid fixture. Args: None. Returns: JSON text."""
    return json.dumps({
        "scene_interpretation": "UNKNOWN", "recommendation": "ABSTAIN",
        "supporting_object_ids": ["O1"], "reason_codes": ["INSUFFICIENT_CONTEXT"],
        "required_checks": [], "evidence_conflicts": [],
        "explanation": "The available context is incomplete.",
    })


class FakeModel:
    """Controlled lifecycle fixture. Args: config, events and optional failure modes."""

    def __init__(self, config, events, fail_load=False, fail_generate=False):
        """Store fixture state. Args: config/events and failure flags. Returns: None."""
        self.model_id = config.id
        self.events = events
        self.fail_load = fail_load
        self.fail_generate = fail_generate

    def load(self):
        """Record loading. Args: None. Returns: None."""
        self.events.append(("load", self.model_id))
        if self.fail_load:
            raise RuntimeError("controlled load failure")

    def generate(self, prompt):
        """Emit chunks or a partial failure. Args: prompt is a request. Yields: Text."""
        self.events.append(("generate", self.model_id, prompt.sample_id, prompt.variant_id))
        if self.fail_generate:
            yield "partial"
            raise RuntimeError("controlled generation failure")
        yield answer()

    def unload(self):
        """Record resource release. Args: None. Returns: None."""
        self.events.append(("unload", self.model_id))


def mutating_template(sample, actions, system):
    """Violate the data contract deliberately. Args: template inputs. Returns: Text."""
    sample.scene["objects"].clear()
    return "invalid mutation"


class ExperimentTests(unittest.TestCase):
    """Exercise real scene exports with injected lightweight model sessions."""

    def setUp(self):
        """Build one causal synthetic scene sample. Args: None. Returns: None."""
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        source = self.root / "source.mcap"
        source.write_bytes(b"fixture")
        config = PipelineConfig(
            require_camera=True,
            stopped=StoppedVehicleConfig(min_stationary_duration_s=0),
        )
        pipeline = ScenePipeline(config, ExtractorRegistry((SyntheticExtractor(),)), plots=False)
        self.sample = next(pipeline.iter_from_messages(
            SceneSource("fixture", (source,)), recording(8, config.camera_topic),
        ))
        self.directory = SampleWriter(self.root / "samples").write(self.sample)
        self.loaded = SampleLoader().load(self.directory)
        self.config = load_config(RESOURCES / "configs" / "baseline.yaml")
        self.builder = PromptBuilder(RESOURCES)

    def tearDown(self):
        """Remove isolated fixtures. Args: None. Returns: None."""
        self.temp.cleanup()

    def test_old_samples_filter_unknown_and_preserve_ids(self):
        """Filtering repairs references without renumbering or mutating source data."""
        scene = deepcopy(self.sample.summary)
        extra = deepcopy(scene["objects"][0])
        extra["id"] = "O8"
        extra["relevance"]["status"] = "unknown"
        scene["objects"].append(extra)
        scene["ego_waiting"]["blocking_object_ids"].append("O8")
        scene["ego_waiting"]["blocking_object_id"] = "O8"
        original = deepcopy(scene)
        data = build_sample_data(scene, {})
        self.assertEqual(data.object_ids, ("O1",))
        self.assertIsNone(data.scene["ego_waiting"]["blocking_object_id"])
        self.assertEqual(data.quality["excluded_uncertain_count"], 1)
        self.assertEqual(scene, original)

    def test_four_templates_share_ids_actions_and_do_not_mutate(self):
        """Every representation uses the same facts and a dynamically bound schema."""
        before = self.loaded.data.to_dict()
        prompts = [self.builder.build(self.loaded, variant) for variant in self.config.variants]
        self.assertEqual(len(set(prompt.text for prompt in prompts)), 4)
        for prompt in prompts:
            self.assertEqual(prompt.response_schema["properties"]["supporting_object_ids"]["items"]["enum"], ["O1"])
            self.assertIn("O1", prompt.text)
            self.assertNotIn("CHECK_O1_INTERACTION", prompt.text)
            self.assertEqual(prompt.provenance["action_set"], "semantic_maneuvers_v1")
            self.assertIn("unknown", prompt.text.lower())
        self.assertEqual(self.loaded.data.to_dict(), before)

    def test_empty_objects_allow_only_empty_references(self):
        """An empty selection has a valid schema that rejects invented IDs."""
        from jsonschema import Draft202012Validator

        actions = ActionSetLoader(RESOURCES / "actions").load("semantic_maneuvers_v1")
        schema = response_schema(actions, ())
        Draft202012Validator.check_schema(schema)
        document = json.loads(answer())
        self.assertFalse(Draft202012Validator(schema).is_valid(document))
        document["supporting_object_ids"] = []
        self.assertTrue(Draft202012Validator(schema).is_valid(document))

    def test_mutating_template_is_rejected_without_changing_sample(self):
        """A faulty formatter cannot contaminate later experiments."""
        manager = TemplateManager((Template("mutating_v1", mutating_template),))
        builder = PromptBuilder(RESOURCES, manager)
        variant = replace(self.config.variants[0], template="mutating_v1")
        with self.assertRaisesRegex(ValueError, "mutated"):
            builder.build(self.loaded, variant)
        self.assertEqual(self.loaded.data.object_ids, ("O1",))

    def test_image_requirement_and_text_only_variant(self):
        """Image delivery follows the variant and is reflected in the facts."""
        sample = replace(self.loaded, image=None)
        with self.assertRaisesRegex(ValueError, "requires an image"):
            self.builder.build(sample, self.config.variants[0])
        variant = replace(self.config.variants[0], include_image=False)
        prompt = self.builder.build(sample, variant)
        self.assertIsNone(prompt.image)
        self.assertIn('"attached_to_prompt": false', prompt.text)

    def test_prepare_has_no_model_calls_and_excludes_ground_truth(self):
        """Preparation is offline and does not expose manual labels to templates."""
        annotation = annotation_draft(self.loaded.sample_id, "semantic_maneuvers_v1")
        annotation["description"] = "SECRET_MANUAL_EXPECTATION"
        (self.directory / "ground_truth.yaml").write_text(yaml.safe_dump(annotation))
        config = replace(self.config, models=())
        roots = LLMPipeline(config).run((self.directory,), run_id="prepare_test")
        root = roots[0]
        self.assertTrue((root / "review.md").exists())
        self.assertFalse((root / "models").exists())
        for path in (root / "prompts").glob("*/prompt.txt"):
            self.assertNotIn("SECRET_MANUAL_EXPECTATION", path.read_text())
        self.assertIn("SECRET_MANUAL_EXPECTATION", (root / "review.md").read_text())
        self.assertEqual(discover_samples([self.directory]), (self.directory.resolve(),))
        with self.assertRaises(FileExistsError):
            LLMPipeline(config).run((self.directory,), run_id="prepare_test")

    def test_model_outer_loop_all_samples_variants_and_unload(self):
        """Each model is loaded once across the full sample/variant product."""
        second = replace(self.sample, sample_id="sample_second",
                         manifest=dict(self.sample.manifest, sample_id="sample_second"))
        second_dir = SampleWriter(self.root / "samples").write(second)
        events = []
        factories = {name: lambda config: FakeModel(config, events) for name in ("first", "second")}
        config = replace(self.config, models=(ModelConfig("first"), ModelConfig("second")))
        roots = LLMPipeline(config, runner=ModelRunner(factories)).run(
            (self.directory, second_dir), run_models=True, run_id="model_test",
        )
        self.assertEqual(events[0], ("load", "first"))
        self.assertEqual(events[9], ("unload", "first"))
        self.assertEqual(events[10], ("load", "second"))
        self.assertEqual(events[-1], ("unload", "second"))
        for root in roots:
            results = list(root.glob("models/*/*/result.json"))
            self.assertEqual(len(results), 8)
            validation = json.loads(results[0].with_name("validation.json").read_text())
            self.assertEqual(validation["ground_truth_status"], "draft")
            self.assertTrue(validation["output_schema_valid"])

    def test_failed_load_and_generation_are_recorded_and_unloaded(self):
        """Failures remain visible and do not prevent resource cleanup."""
        prompt = self.builder.build(self.loaded, self.config.variants[0])
        for failure in ("load", "generate"):
            events, results = [], []
            runner = ModelRunner({"broken": lambda config: FakeModel(
                config, events, fail_load=failure == "load", fail_generate=failure == "generate",
            )})
            runner.run(ModelConfig("broken"), (prompt,), lambda p, r: results.append(r))
            self.assertEqual(events[-1], ("unload", "broken"))
            self.assertEqual(results[0].status, "error")
            if failure == "generate":
                self.assertEqual(results[0].raw_text, "partial")

    def test_write_error_still_unloads(self):
        """A failing result sink cannot leave a model loaded."""
        events = []
        runner = ModelRunner({"fixture": lambda config: FakeModel(config, events)})
        prompt = self.builder.build(self.loaded, self.config.variants[0])

        def fail_write(prompt, result):
            """Simulate disk failure. Args: request/result. Raises: OSError."""
            raise OSError("disk full")

        with self.assertRaises(OSError):
            runner.run(ModelConfig("fixture"), (prompt,), fail_write)
        self.assertEqual(events[-1], ("unload", "fixture"))

    def test_validation_rejects_invalid_ids_and_incompatible_actions(self):
        """Annotation identity and model contract errors are separate from scoring."""
        prompt = self.builder.build(self.loaded, self.config.variants[0])
        annotation = annotation_draft(self.loaded.sample_id, "another_set_v1")
        parsed = json.loads(answer())
        parsed["supporting_object_ids"] = ["O999"]
        result = ModelResult("fake", "ok", json.dumps(parsed), .1)
        report = compare_output(result, prompt, annotation)
        self.assertFalse(report["output_schema_valid"])
        self.assertEqual(report["ground_truth_status"], "incompatible")
        self.assertEqual(report["comparison"], [])
        self.assertIsNone(report["metrics"])

    def test_manual_revalidation_does_not_rerun_models(self):
        """New labels generate a new comparison while preserving the original run."""
        events = []
        config = replace(self.config, variants=self.config.variants[:1], models=(ModelConfig("fake"),))
        runner = ModelRunner({"fake": lambda config: FakeModel(config, events)})
        root = LLMPipeline(config, runner=runner).run((self.directory,), run_models=True)[0]
        original_events = list(events)
        annotation = annotation_draft(self.loaded.sample_id, "semantic_maneuvers_v1")
        annotation.update(status="complete", description="Manual situation description")
        annotation["expected"] = {"scene_interpretation": "UNKNOWN", "recommendation": "ABSTAIN"}
        (self.directory / "ground_truth.yaml").write_text(yaml.safe_dump(annotation))
        target = validate_saved_run(root)
        report = json.loads(next(target.glob("models/*/*/validation.json")).read_text())
        self.assertEqual(report["ground_truth_status"], "complete")
        self.assertEqual(len(report["comparison"]), 2)
        self.assertEqual(events, original_events)
        old = json.loads(next(root.glob("models/*/*/validation.json")).read_text())
        self.assertEqual(old["ground_truth_status"], "draft")
        self.assertTrue((target / "review.md").exists())

    def test_review_without_model_output_and_invalid_config(self):
        """A bare sample can be reviewed; invalid experiment settings fail early."""
        path = ReviewExporter().export(self.directory)
        self.assertIn("Noch keine Modellantworten", path.read_text())
        with self.assertRaises(ValueError):
            ModelConfig("test", max_tokens=0)
        with self.assertRaises(ValueError):
            VariantConfig("../escape", "a", "b", "c")
        with self.assertRaises(ValueError):
            replace(self.config, variants=(self.config.variants[0], self.config.variants[0]))

    def test_adapter_forwards_options_and_decodes_image(self):
        """The real adapter translates settings and supplies a usable RGB image."""
        calls = []

        class Options:
            """Capture wrapper options. Args: values are generation settings."""

            def __init__(self, **values):
                """Record settings. Args: values are explicit keywords. Returns: None."""
                self.values = values

        class Wrapper:
            """Minimal existing-wrapper contract. Args: None."""

            model_id = "fixture/exact-weights"

            def generate(self, text, *, images=None, options=None):
                """Capture a request. Args: text/images/options. Yields: Answer chunks."""
                calls.append((text, images[0].mode, images[0].size, options.values))
                yield answer()

            def unload(self):
                """Record resource release. Args: None. Returns: None."""
                calls.append("unloaded")

        model = ModelConfig("fixture", max_tokens=321, temperature=0.3)
        session = MLXSession(model, Wrapper, Options)
        prompt = self.builder.build(self.loaded, self.config.variants[0])
        session.load()
        try:
            self.assertEqual("".join(session.generate(prompt)), answer())
            self.assertEqual(session.model_id, "fixture/exact-weights")
            self.assertEqual(calls[0][1], "RGB")
            self.assertEqual(calls[0][3]["max_tokens"], 321)
        finally:
            session.unload()
        self.assertEqual(calls[-1], "unloaded")

    def test_invalid_json_and_incomplete_annotation_are_not_scored(self):
        """Parsing errors and invalid annotations remain visible without invented KPIs."""
        prompt = self.builder.build(self.loaded, self.config.variants[0])
        annotation = annotation_draft(self.loaded.sample_id, "semantic_maneuvers_v1")
        annotation["status"] = "complete"
        report = compare_output(ModelResult("fake", "ok", "not JSON", .1), prompt, annotation)
        self.assertFalse(report["output_schema_valid"])
        self.assertIsNone(report["parsed_output"])
        self.assertEqual(report["ground_truth_status"], "invalid")
        self.assertEqual(report["comparison"], [])
        self.assertIsNone(report["metrics"])

    def test_legacy_loader_without_sample_data_and_missing_annotation(self):
        """Older scene exports remain usable without creating annotation facts."""
        (self.directory / "sample_data.json").unlink()
        loaded = SampleLoader().load(self.directory)
        prompt = self.builder.build(loaded, self.config.variants[0])
        report = compare_output(ModelResult("fake", "ok", answer(), .1), prompt, None)
        self.assertEqual(loaded.data.object_ids, ("O1",))
        self.assertEqual(report["ground_truth_status"], "missing")
        self.assertTrue(report["output_schema_valid"])


if __name__ == "__main__":
    unittest.main()
