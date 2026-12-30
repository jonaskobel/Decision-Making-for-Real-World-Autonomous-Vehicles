"""Exercise legacy and compact action contracts without real samples or models."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
import yaml

from scenes.types import SampleData
from llm_pipeline_old.config import ModelConfig, VariantConfig, load_config
from llm_pipeline_old.pipeline import validate_saved_run
from llm_pipeline_old.prompting.builder import PromptBuilder
from llm_pipeline_old.prompting.formatting import response_schema
from llm_pipeline_old.prompting.loaders import ActionSetLoader
from llm_pipeline_old.review import ReviewExporter
from llm_pipeline_old.run_loader import load_prompt
from llm_pipeline_old.types import LoadedSample, ModelResult
from llm_pipeline_old.validation import (
    annotation_draft,
    compare_output,
    ground_truth_status,
    schema_errors,
)
from llm_pipeline_old.writer import ExperimentWriter

RESOURCES = Path(__file__).resolve().parents[3] / "experiments"
LABEL_FIELDS = {
    "action",
    "reason_codes",
    "scene",
    "ego_lane",
    "reason_code_ego_lane",
    "left_ego",
    "reason_code_left",
    "right_ego",
    "reason_code_right",
}


class ActionContractTests(unittest.TestCase):
    """Check public prompt, annotation and persistence behavior for both sets."""

    def setUp(self):
        """Create one entirely synthetic scene. Args: None. Returns: None."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        image = self.directory / "camera.jpg"
        Image.new("RGB", (2, 2), (0, 0, 0)).save(image)
        scene = {
            "decision_time_ns": 1_000_000_000,
            "analysis": {"corridor_source": "ego_heading"},
            "ego": {"speed_mps": 0.0},
            "ego_waiting": {"causal_relationship": "not_established"},
            "route": {"direction": None, "number_of_total_lanes": None},
            "left_lane": {"same_direction": None, "legal_for_ego": None},
            "traffic_signal": {"state": None, "associated_with_ego": False},
            "intersection": {"is_intersection": None},
            "objects": [
                {
                    "id": "O7",
                    "blocks_ego_corridor": True,
                    "relative_position_m": {"forward": 8.0, "left": 0.0},
                }
            ],
        }
        self.sample = LoadedSample(
            "synthetic_scene",
            self.directory,
            SampleData(scene, {"status": "available"}, {"excluded_uncertain_count": 0}),
            image,
            {"sample_id": "synthetic_scene"},
        )
        self.builder = PromptBuilder(RESOURCES)
        self.loader = ActionSetLoader(RESOURCES / "actions")

    def compact_prompt(self, template="full_json_v1"):
        """Build compact labels. Args: template is registered. Returns: PreparedPrompt."""
        return self.builder.build(
            self.sample,
            VariantConfig(
                "compact_labels",
                template,
                "semantic_advisor_v2",
                "semantic_maneuvers_v2",
            ),
        )

    def legacy_prompt(self):
        """Build the historical response. Args: None. Returns: PreparedPrompt."""
        return self.builder.build(
            self.sample,
            VariantConfig(
                "legacy",
                "full_json_v1",
                "semantic_advisor_v1",
                "semantic_maneuvers_v1",
            ),
        )

    def reference(self, prompt, expected):
        """Create a manual reference fixture. Args: prompt and values. Returns: Mapping."""
        return {
            "schema_version": "1.0",
            "sample_id": prompt.sample_id,
            "action_set": prompt.provenance["action_set"],
            "status": "complete",
            "description": "SYNTHETIC_REFERENCE_DESCRIPTION_ONLY",
            "expected": deepcopy(expected),
        }

    def test_both_versioned_action_sets_load(self):
        """Load schemas with distinct output names. Args: None. Returns: None."""
        old = self.loader.load("semantic_maneuvers_v1")
        new = self.loader.load("semantic_maneuvers_v2")
        self.assertIn("recommendation", old.document["response_schema"]["properties"])
        self.assertEqual(
            set(new.document["response_schema"]["properties"]), LABEL_FIELDS
        )

    def test_action_loader_rejects_invalid_contract_documents(self):
        """Reject unusable schemas early. Args: None. Returns: None."""
        cases = [
            None,
            {"type": "array", "items": {"type": "string"}},
            {"type": "object", "properties": {}},
            {
                "type": "object",
                "properties": {"action": {"type": "string"}},
                "required": ["missing"],
            },
        ]
        path = self.directory / "invalid.yaml"
        for schema in cases:
            with self.subTest(schema=schema):
                path.write_text(
                    yaml.safe_dump(
                        {
                            "id": "invalid",
                            "text": "Return the declared fields.",
                            "response_schema": schema,
                        }
                    ),
                    encoding="utf-8",
                )
                with self.assertRaises(ValueError):
                    ActionSetLoader(self.directory).load("invalid")

    def test_legacy_object_references_are_bound_and_schema_is_not_mutated(self):
        """Keep historical ID restrictions. Args: None. Returns: None."""
        actions = self.loader.load("semantic_maneuvers_v1")
        original = deepcopy(actions.document)
        bound = response_schema(actions, ("O7",))
        answer = {
            "scene_interpretation": "TRAFFIC_RELATED_WAITING_LIKELY",
            "recommendation": "WAIT",
            "supporting_object_ids": ["O7"],
            "reason_codes": ["TRAFFIC_QUEUE_CUES"],
            "required_checks": [],
            "evidence_conflicts": [],
            "explanation": "The queue warrants waiting.",
        }
        self.assertEqual(schema_errors(answer, bound), [])
        self.assertTrue(
            schema_errors(dict(answer, supporting_object_ids=["O8"]), bound)
        )
        empty = response_schema(actions, ())
        self.assertEqual(
            schema_errors(dict(answer, supporting_object_ids=[]), empty), []
        )
        self.assertTrue(schema_errors(answer, empty))
        self.assertEqual(actions.document, original)

    def test_all_baseline_presentations_still_build(self):
        """Retain v1 prompt compatibility. Args: None. Returns: None."""
        config = load_config(RESOURCES / "configs/baseline.yaml")
        for variant in config.variants:
            with self.subTest(variant=variant.id):
                prompt = self.builder.build(self.sample, variant)
                self.assertIn("recommendation", prompt.response_schema["properties"])
                self.assertEqual(
                    prompt.response_schema["properties"]["supporting_object_ids"][
                        "items"
                    ]["enum"],
                    ["O7"],
                )

    def test_all_compact_presentations_use_only_nine_output_fields(self):
        """Build coherent v2 presentations. Args: None. Returns: None."""
        config = load_config(RESOURCES / "configs/scene_labels_v2.yaml")
        before = self.sample.data.to_dict()
        for variant in config.variants:
            with self.subTest(variant=variant.id):
                prompt = self.builder.build(self.sample, variant)
                self.assertEqual(
                    set(prompt.response_schema["properties"]), LABEL_FIELDS
                )
                self.assertEqual(set(prompt.response_schema["required"]), LABEL_FIELDS)
                self.assertNotIn('"supporting_object_ids"', prompt.text)
                self.assertNotIn('"explanation"', prompt.text)
                self.assertNotIn('"required_checks"', prompt.text)
                self.assertNotIn(
                    "PASSING OUTSIDE AN ADJACENT SAME-DIRECTION LANE", prompt.text
                )
                self.assertNotIn("SLOW_DOWN", prompt.text)
                self.assertNotIn("CONSIDER_LANE_CHANGE_LEFT", prompt.text)
                self.assertEqual(
                    prompt.provenance["system_prompt"], "semantic_advisor_v2"
                )
                example = prompt.provenance["action_document"]["example"]
                self.assertEqual(schema_errors(example, prompt.response_schema), [])
        self.assertEqual(self.sample.data.to_dict(), before)

    def test_v2_rejects_legacy_system_and_maneuver_presentations(self):
        """Expose mismatched resources explicitly. Args: None. Returns: None."""
        for template, system in [
            ("full_json_v1", "semantic_advisor_v1"),
            ("maneuver_alternatives_v1", "semantic_advisor_v2"),
            ("staged_assessment_v1", "semantic_advisor_v2"),
        ]:
            with self.subTest(template=template, system=system):
                with self.assertRaises(ValueError):
                    self.builder.build(
                        self.sample,
                        VariantConfig(
                            "mismatch",
                            template,
                            system,
                            "semantic_maneuvers_v2",
                        ),
                    )

    def test_compact_schema_is_independent_and_never_injects_legacy_ids(self):
        """Bind optional references only when present. Args: None. Returns: None."""
        actions = self.loader.load("semantic_maneuvers_v2")
        original = deepcopy(actions.document)
        for ids in [("O7",), ()]:
            schema = response_schema(actions, ids)
            self.assertEqual(schema, original["response_schema"])
            schema["properties"]["action"]["enum"].append("BAD_MUTATION")
            self.assertEqual(actions.document, original)

    def test_compact_validation_enforces_hypotheses_and_single_codes(self):
        """Keep semantic constraints active in comparison. Args: None. Returns: None."""
        prompt = self.compact_prompt()
        valid = prompt.provenance["action_document"]["example"]
        cases = [
            {"reason_code_ego_lane": "ROAD_MARKS"},
            {"reason_code_ego_lane": "UNKNOWN"},
            {"reason_code_ego_lane": None},
            {"reason_code_ego_lane": ""},
            {"left_ego": "UNKNOWN_TURN_LANE", "reason_code_left": "PROBABLY_CURB"},
            {"right_ego": "UNKNOWN_SPACE", "reason_code_right": "NO_ROAD"},
            {"reason_codes": ["RED_CUE"]},
            {"scene": "RURAL_ROAD"},
            {"action": "ABSTAIN"},
            {"explanation": "Unexpected extra field"},
        ]
        for update in cases:
            with self.subTest(update=update):
                result = ModelResult(
                    "synthetic", "ok", json.dumps(dict(valid, **update)), 0.0
                )
                compared = compare_output(result, prompt, None)
                self.assertFalse(compared["output_schema_valid"])
                self.assertTrue(compared["output_errors"])

    def test_complete_compact_reference_compares_all_nine_fields(self):
        """Compare valid v2 annotations without legacy fields. Args: None. Returns: None."""
        prompt = self.compact_prompt()
        expected = prompt.provenance["action_document"]["example"]
        reference = self.reference(prompt, expected)
        result = ModelResult("synthetic", "ok", json.dumps(expected), 0.0)
        compared = compare_output(result, prompt, reference)
        self.assertTrue(compared["output_schema_valid"])
        self.assertEqual(compared["ground_truth_status"], "complete")
        self.assertEqual(compared["ground_truth_errors"], [])
        self.assertEqual({row["field"] for row in compared["comparison"]}, LABEL_FIELDS)
        self.assertTrue(
            all(row["expected"] == row["actual"] for row in compared["comparison"])
        )
        self.assertNotIn(reference["description"], prompt.text)
        incomplete = deepcopy(reference)
        del incomplete["expected"]["reason_code_right"]
        self.assertEqual(ground_truth_status(incomplete, prompt)[0], "invalid")
        other_set = dict(reference, action_set="semantic_maneuvers_v1")
        self.assertEqual(ground_truth_status(other_set, prompt)[0], "incompatible")

    def test_legacy_minimal_annotations_remain_complete(self):
        """Keep existing manual reference compatibility. Args: None. Returns: None."""
        prompt = self.legacy_prompt()
        expected = {"scene_interpretation": "UNKNOWN", "recommendation": "WAIT"}
        self.assertEqual(
            ground_truth_status(self.reference(prompt, expected), prompt),
            ("complete", []),
        )
        draft = annotation_draft(self.sample.sample_id, "semantic_maneuvers_v1")
        self.assertEqual(
            draft["expected"], {"scene_interpretation": None, "recommendation": None}
        )
        schema_draft = annotation_draft(
            self.sample.sample_id, "semantic_maneuvers_v1", prompt.response_schema
        )
        self.assertEqual(schema_draft["expected"], draft["expected"])

    def test_prepare_reload_and_revalidate_compact_artifacts(self):
        """Exercise persistence and offline review. Args: None. Returns: None."""
        config = replace(
            load_config(RESOURCES / "configs/scene_labels_v2.yaml"), models=()
        )
        prompts = tuple(
            self.builder.build(self.sample, variant) for variant in config.variants
        )
        writer = ExperimentWriter()
        root, saved = writer.prepare(self.sample, prompts, config, "synthetic_run")
        source = self.directory / "ground_truth.yaml"
        draft = yaml.safe_load(source.read_text(encoding="utf-8"))
        self.assertEqual(set(draft["expected"]), LABEL_FIELDS)
        self.assertTrue(all(value is None for value in draft["expected"].values()))
        self.assertEqual(draft["status"], "draft")
        for original in saved:
            restored = load_prompt(root, original.variant_id)
            self.assertEqual(restored, original)
        restored = load_prompt(root, saved[0].variant_id)
        expected = restored.provenance["action_document"]["example"]
        result = ModelResult("synthetic", "ok", json.dumps(expected), 0.0)
        comparison = compare_output(result, restored, draft)
        writer.write_result(
            root, restored, ModelConfig("synthetic"), result, comparison
        )
        self.assertTrue(ReviewExporter().export(root).is_file())
        source.write_text(
            yaml.safe_dump(self.reference(restored, expected)), encoding="utf-8"
        )
        validated = validate_saved_run(root)
        path = validated / "models/synthetic" / restored.variant_id / "validation.json"
        later = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(later["output_schema_valid"])
        self.assertEqual(later["ground_truth_status"], "complete")
        self.assertEqual(len(later["comparison"]), 9)
        self.assertTrue((validated / "review.md").is_file())
        self.assertEqual(
            yaml.safe_load((root / "ground_truth.yaml").read_text())["status"], "draft"
        )
        with self.assertRaises(FileExistsError):
            writer.prepare(self.sample, prompts, config, "synthetic_run")

    def test_existing_annotation_bytes_are_preserved_for_new_action_set(self):
        """Keep user annotations instead of migrating them. Args: None. Returns: None."""
        annotation = self.directory / "ground_truth.yaml"
        content = b"# Human comment\naction_set: semantic_maneuvers_v1\nstatus: draft\n"
        annotation.write_bytes(content)
        prompt = self.compact_prompt()
        config = replace(
            load_config(RESOURCES / "configs/scene_labels_v2.yaml"), models=()
        )
        root, _ = ExperimentWriter().prepare(
            self.sample, (prompt,), config, "preserve_reference"
        )
        self.assertEqual(annotation.read_bytes(), content)
        self.assertEqual((root / "ground_truth.yaml").read_bytes(), content)


if __name__ == "__main__":
    unittest.main()
