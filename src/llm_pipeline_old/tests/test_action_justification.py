"""Test compact side justifications using synthetic scenes and no model calls."""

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
from llm_pipeline_old.prompting.formatting import output_instructions, response_schema
from llm_pipeline_old.prompting.loaders import ActionSetLoader
from llm_pipeline_old.run_loader import load_prompt
from llm_pipeline_old.types import LoadedSample, ModelResult
from llm_pipeline_old.validation import (
    compare_output,
    ground_truth_status,
    schema_errors,
)
from llm_pipeline_old.writer import ExperimentWriter

RESOURCES = Path(__file__).resolve().parents[3] / "experiments"
FIELDS = {
    "action",
    "reason_codes",
    "scene",
    "ego_lane",
    "reason_code_ego_lane",
    "left_ego",
    "reason_code_left",
    "right_ego",
    "reason_code_right",
    "justify_left",
    "justify_right",
}
ACTIVE = ("CANDIDATE", "ACTOR_CHECK")


def candidate_label(**updates):
    """Describe a candidate next to a curb. Args: updates replace codes. Returns: Label."""
    return dict(
        {
            "action": "CONSIDER_LANE_CHANGE_LEFT",
            "reason_codes": "LOCAL_OBSTRUCTION_BLOCKS_ROAD",
            "scene": "URBAN_ROAD",
            "ego_lane": "DRIVING_LANE",
            "reason_code_ego_lane": "ROAD_GEOMETRY",
            "left_ego": "DRIVING_LANE",
            "reason_code_left": "ROAD_MARKS",
            "right_ego": "CURB",
            "reason_code_right": "NO_ROAD",
            "justify_left": "ACTOR_CHECK",
            "justify_right": "NO_SPACE",
        },
        **updates,
    )


class ActionJustificationTests(unittest.TestCase):
    """Enforce candidate/rejection consistency and exercise the generic workflow."""

    def setUp(self):
        """Create synthetic unknown-rear context. Args: None. Returns: None."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        image = self.directory / "camera.jpg"
        Image.new("RGB", (2, 2), (0, 0, 0)).save(image)
        data = SampleData(
            {
                "decision_time_ns": 2_000_000_000,
                "analysis": {"corridor_source": "ego_heading"},
                "ego": {"speed_mps": 1.5},
                "ego_waiting": {"causal_relationship": "not_established"},
                "route": {"direction": None, "number_of_total_lanes": None},
                "left_lane": {
                    "same_direction": None,
                    "legal_for_ego": None,
                    "rear_gap_safe": None,
                    "predicted_conflict": None,
                },
                "traffic_signal": {"state": None, "associated_with_ego": False},
                "intersection": {"is_intersection": None},
                "objects": [
                    {
                        "id": "O7",
                        "blocks_ego_corridor": False,
                        "relative_position_m": {"forward": -2.0, "left": 3.0},
                        "speed_mps": 6.0,
                        "predicted_conflict": None,
                    }
                ],
            },
            {"status": "available"},
            {"excluded_uncertain_count": 0},
        )
        self.sample = LoadedSample(
            "synthetic_justification",
            self.directory,
            data,
            image,
            {"sample_id": "synthetic_justification"},
        )
        self.builder = PromptBuilder(RESOURCES)
        self.actions = ActionSetLoader(RESOURCES / "actions").load(
            "semantic_maneuvers_v3"
        )
        self.schema = self.actions.document["response_schema"]

    def assert_valid(self, label):
        """Check an independently constructed answer. Args: label. Returns: None."""
        self.assertEqual(schema_errors(label, self.schema), [])

    def assert_invalid(self, label):
        """Require a contract diagnostic. Args: label. Returns: None."""
        self.assertTrue(schema_errors(label, self.schema))

    def prompt(self):
        """Build v3 without inference. Args: None. Returns: PreparedPrompt."""
        return self.builder.build(
            self.sample,
            VariantConfig(
                "justified",
                "full_json_v1",
                "semantic_advisor_v3",
                "semantic_maneuvers_v3",
            ),
        )

    def reference(self, prompt, expected):
        """Supply manual synthetic expectations. Args: prompt/label. Returns: Mapping."""
        return {
            "schema_version": "1.0",
            "sample_id": prompt.sample_id,
            "action_set": "semantic_maneuvers_v3",
            "status": "complete",
            "description": "SYNTHETIC_MANUAL_JUSTIFICATION_REFERENCE",
            "expected": deepcopy(expected),
        }

    def test_all_presentations_build_exactly_eleven_scalar_fields(self):
        """Build the runnable config coherently. Args: None. Returns: None."""
        config = load_config(RESOURCES / "configs/scene_labels_v3.yaml")
        before = self.sample.data.to_dict()
        self.assertEqual(len(config.variants), 4)
        for variant in config.variants:
            with self.subTest(variant=variant.id):
                prompt = self.builder.build(self.sample, variant)
                self.assertEqual(set(prompt.response_schema["properties"]), FIELDS)
                self.assertEqual(set(prompt.response_schema["required"]), FIELDS)
                self.assertEqual(
                    prompt.provenance["system_prompt"], "semantic_advisor_v3"
                )
                self.assertNotIn('"supporting_object_ids"', prompt.text)
                self.assertNotIn('"explanation"', prompt.text)
                self.assert_valid(candidate_label())
                self.assertEqual(
                    schema_errors(
                        self.actions.document["example"], prompt.response_schema
                    ),
                    [],
                )
        self.assertEqual(self.sample.data.to_dict(), before)
        for key in FIELDS:
            with self.subTest(non_scalar=key):
                label = candidate_label()
                label[key] = [label[key]]
                self.assert_invalid(label)
        self.assert_invalid(dict(candidate_label(), explanation="Extra prose"))

    def test_short_instructions_omit_schema_but_retain_strict_validation(self):
        """Keep schema validation outside model instructions. Args: None. Returns: None."""
        marker = "Return only valid JSON matching this schema:\n"
        config = load_config(RESOURCES / "configs/scene_labels_v3.yaml")
        for variant in config.variants:
            with self.subTest(variant=variant.id):
                prompt = self.builder.build(self.sample, variant)
                instruction = self.actions.document["output_instructions"]
                self.assertEqual(
                    output_instructions(self.actions, self.sample.data), instruction
                )
                self.assertIn(instruction, prompt.text)
                self.assertNotIn("$defs", prompt.text)
                self.assertNotIn("additionalProperties", prompt.text)
                self.assertEqual(prompt.response_schema, self.schema)
                self.assertEqual(
                    schema_errors(candidate_label(), prompt.response_schema), []
                )
                self.assertTrue(
                    schema_errors(
                        candidate_label(action="WAIT"), prompt.response_schema
                    )
                )
        for version in ["v1", "v2"]:
            with self.subTest(unchanged_format=version):
                actions = ActionSetLoader(RESOURCES / "actions").load(
                    f"semantic_maneuvers_{version}"
                )
                bound = response_schema(actions, self.sample.data.object_ids)
                pretty = json.dumps(
                    bound, ensure_ascii=False, indent=2, allow_nan=False
                )
                self.assertEqual(
                    output_instructions(actions, self.sample.data), marker + pretty
                )

    def test_unknown_rear_and_nearby_actor_do_not_veto_candidate(self):
        """Keep execution checks distinct from vetoes. Args: None. Returns: None."""
        prompt = self.prompt()
        self.assertIsNone(self.sample.data.scene["left_lane"]["rear_gap_safe"])
        self.assertIsNone(self.sample.data.scene["objects"][0]["predicted_conflict"])
        result = ModelResult("synthetic", "ok", json.dumps(candidate_label()), 0.0)
        self.assertTrue(compare_output(result, prompt, None)["output_schema_valid"])
        for action in ["WAIT", "STOP"]:
            for side_code in ACTIVE:
                with self.subTest(action=action, side_code=side_code):
                    self.assert_invalid(
                        candidate_label(action=action, justify_left=side_code)
                    )

    def test_local_obstruction_accepts_concrete_exclusions_for_wait_or_stop(self):
        """Require concrete rejected alternatives. Args: None. Returns: None."""
        for action in ["WAIT", "STOP"]:
            for code in ["BLOCKED", "RESTRICTED", "ROUTE_MISMATCH", "CONFLICT"]:
                with self.subTest(action=action, code=code):
                    self.assert_valid(candidate_label(action=action, justify_left=code))
            self.assert_invalid(candidate_label(action=action, justify_left="PRIORITY"))
            self.assert_invalid(
                candidate_label(action=action, justify_left="NOT_NEEDED")
            )

    def test_active_right_is_selected_only_when_left_is_rejected(self):
        """Select the usable side consistently. Args: None. Returns: None."""
        for code in ACTIVE:
            label = candidate_label(
                action="CONSIDER_LANE_CHANGE_RIGHT",
                justify_left="BLOCKED",
                right_ego="DRIVING_LANE",
                reason_code_right="ROAD_MARKS",
                justify_right=code,
            )
            with self.subTest(code=code):
                self.assert_valid(label)
                self.assert_invalid(dict(label, action="WAIT"))
                self.assert_invalid(dict(label, action="CONSIDER_LANE_CHANGE_LEFT"))
                self.assert_invalid(dict(label, action="CONSIDER_PASSING_RIGHT"))
        passing = candidate_label(
            action="CONSIDER_PASSING_RIGHT",
            justify_left="BLOCKED",
            right_ego="SHOULDER",
            reason_code_right="ROAD_GEOMETRY",
            justify_right="CANDIDATE",
        )
        self.assert_valid(passing)
        self.assert_invalid(dict(passing, action="CONSIDER_LANE_CHANGE_RIGHT"))

    def test_both_active_sides_follow_left_tie_break(self):
        """Avoid two admissible selected actions. Args: None. Returns: None."""
        for left in ACTIVE:
            for right in ACTIVE:
                label = candidate_label(
                    justify_left=left,
                    right_ego="DRIVING_LANE",
                    reason_code_right="ROAD_MARKS",
                    justify_right=right,
                )
                with self.subTest(left=left, right=right):
                    self.assert_valid(label)
                    self.assert_invalid(
                        dict(label, action="CONSIDER_LANE_CHANGE_RIGHT")
                    )

    def test_lane_change_and_passing_follow_the_selected_topology(self):
        """Keep adjacent-lane and other bypass labels distinct. Args: None. Returns: None."""
        for side, guess, selected in [
            ("DRIVING_LANE", "ROAD_MARKS", "CONSIDER_LANE_CHANGE_LEFT"),
            ("UNKNOWN_LANE", "PROBABLY_DRIVING_LANE", "CONSIDER_LANE_CHANGE_LEFT"),
            ("UNKNOWN_SPACE", "PROBABLY_DRIVING_LANE", "CONSIDER_LANE_CHANGE_LEFT"),
            ("BUS_LANE", "ROAD_MARKS", "CONSIDER_LANE_CHANGE_LEFT"),
            ("UNKNOWN_LANE", "PROBABLY_BUS_LANE", "CONSIDER_LANE_CHANGE_LEFT"),
            ("UNKNOWN_SPACE", "PROBABLY_BUS_LANE", "CONSIDER_LANE_CHANGE_LEFT"),
            ("OPPOSING_LANE", "ROAD_MARKS", "CONSIDER_PASSING_LEFT"),
            ("UNKNOWN_LANE", "PROBABLY_OPPOSING_LANE", "CONSIDER_PASSING_LEFT"),
            ("UNKNOWN_SPACE", "PROBABLY_OPPOSING_LANE", "CONSIDER_PASSING_LEFT"),
            ("SHOULDER", "ROAD_GEOMETRY", "CONSIDER_PASSING_LEFT"),
            ("UNKNOWN_SPACE", "PROBABLY_SHOULDER", "CONSIDER_PASSING_LEFT"),
        ]:
            label = candidate_label(
                action=selected, left_ego=side, reason_code_left=guess
            )
            other = (
                "CONSIDER_PASSING_LEFT"
                if selected.endswith("LANE_CHANGE_LEFT")
                else "CONSIDER_LANE_CHANGE_LEFT"
            )
            with self.subTest(side=side, guess=guess):
                self.assert_valid(label)
                self.assert_invalid(dict(label, action=other))
        intersection = candidate_label(
            scene="INTERSECTION",
            ego_lane="TURN_LANE_STRAIGHT",
            reason_code_ego_lane="ROAD_MARKS",
            left_ego="UNKNOWN_TURN_LANE",
            reason_code_left="PROBABLY_STRAIGHT",
        )
        self.assert_valid(intersection)
        self.assert_invalid(dict(intersection, action="CONSIDER_PASSING_LEFT"))
        restricted_bus = candidate_label(
            action="WAIT",
            left_ego="BUS_LANE",
            reason_code_left="SIGNS",
            justify_left="RESTRICTED",
        )
        self.assert_valid(restricted_bus)

    def test_boundary_and_known_lane_exclusions_are_not_contradictory(self):
        """Reject implausible side explanations. Args: None. Returns: None."""
        for boundary in ["CURB", "NO_ROAD"]:
            label = candidate_label(right_ego=boundary)
            self.assert_valid(label)
            for code in ["CANDIDATE", "ACTOR_CHECK", "BLOCKED", "NO_PATH_EVIDENCE"]:
                with self.subTest(boundary=boundary, code=code):
                    self.assert_invalid(dict(label, justify_right=code))
        for code in ["NO_SPACE", "NO_PATH_EVIDENCE"]:
            with self.subTest(known_lane_exclusion=code):
                self.assert_invalid(candidate_label(action="WAIT", justify_left=code))
        uncertain = candidate_label(
            action="WAIT",
            left_ego="UNKNOWN_SPACE",
            reason_code_left="PROBABLY_OPPOSING_LANE",
            justify_left="NO_PATH_EVIDENCE",
        )
        self.assert_valid(uncertain)

    def test_continue_and_priority_waiting_have_matching_side_reasons(self):
        """Keep traffic priority above bypass candidates. Args: None. Returns: None."""
        for reason in ["GREEN_CUE", "LEAD_MOVING", "GAP_AVAILABLE"]:
            label = candidate_label(
                action="CONTINUE_ROUTE",
                reason_codes=reason,
                justify_left="NOT_NEEDED",
                justify_right="NOT_NEEDED",
            )
            with self.subTest(continue_reason=reason):
                self.assert_valid(label)
                self.assert_invalid(dict(label, justify_left="CANDIDATE"))
                self.assert_invalid(dict(label, justify_right="NO_SPACE"))
        for reason in ["RED_CUE", "CROSSING", "QUEUE", "STOP_CUE"]:
            for action in ["WAIT", "STOP"]:
                label = candidate_label(
                    action=action, reason_codes=reason, justify_left="PRIORITY"
                )
                with self.subTest(reason=reason, action=action):
                    self.assert_valid(label)
                    self.assert_invalid(
                        dict(
                            label,
                            action="CONSIDER_LANE_CHANGE_LEFT",
                            justify_left="ACTOR_CHECK",
                        )
                    )
                    self.assert_invalid(dict(label, justify_left="NOT_NEEDED"))

    def test_forced_hypotheses_remain_required(self):
        """Do not lose the nine-field uncertainty contract. Args: None. Returns: None."""
        unknown = candidate_label(
            left_ego="UNKNOWN_LANE", reason_code_left="PROBABLY_DRIVING_LANE"
        )
        self.assert_valid(unknown)
        for guess in [None, "", "UNKNOWN", "ROAD_MARKS", "PROBABLY_CURB"]:
            with self.subTest(guess=guess):
                self.assert_invalid(dict(unknown, reason_code_left=guess))
        self.assert_invalid(candidate_label(action="ABSTAIN"))

    def test_persist_reload_and_compare_all_eleven_reference_fields(self):
        """Use generic annotation and saved-run APIs. Args: None. Returns: None."""
        config = replace(
            load_config(RESOURCES / "configs/scene_labels_v3.yaml"), models=()
        )
        prompts = tuple(
            self.builder.build(self.sample, variant) for variant in config.variants
        )
        writer = ExperimentWriter()
        root, saved = writer.prepare(self.sample, prompts, config, "justification_run")
        source = self.directory / "ground_truth.yaml"
        draft = yaml.safe_load(source.read_text(encoding="utf-8"))
        self.assertEqual(set(draft["expected"]), FIELDS)
        self.assertTrue(all(value is None for value in draft["expected"].values()))
        for original in saved:
            self.assertEqual(load_prompt(root, original.variant_id), original)
        prompt = load_prompt(root, saved[0].variant_id)
        label = candidate_label()
        reference = self.reference(prompt, label)
        self.assertEqual(ground_truth_status(reference, prompt), ("complete", []))
        incomplete = deepcopy(reference)
        del incomplete["expected"]["justify_right"]
        self.assertEqual(ground_truth_status(incomplete, prompt)[0], "invalid")
        result = ModelResult("synthetic", "ok", json.dumps(label), 0.0)
        compared = compare_output(result, prompt, reference)
        self.assertTrue(compared["output_schema_valid"])
        self.assertEqual({row["field"] for row in compared["comparison"]}, FIELDS)
        self.assertTrue(
            all(row["actual"] == row["expected"] for row in compared["comparison"])
        )
        writer.write_result(
            root,
            prompt,
            ModelConfig("synthetic"),
            result,
            compare_output(result, prompt, draft),
        )
        source.write_text(yaml.safe_dump(reference), encoding="utf-8")
        validated = validate_saved_run(root)
        report = json.loads(
            (
                validated / "models/synthetic" / prompt.variant_id / "validation.json"
            ).read_text()
        )
        self.assertEqual(report["ground_truth_status"], "complete")
        self.assertEqual(len(report["comparison"]), 11)
        self.assertTrue((validated / "review.md").is_file())
        self.assertEqual(
            yaml.safe_load((root / "ground_truth.yaml").read_text())["status"], "draft"
        )
        self.assertNotIn(reference["description"], prompt.text)


if __name__ == "__main__":
    unittest.main()
