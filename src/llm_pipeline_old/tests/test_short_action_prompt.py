"""Exercise local schema files and short instructions without real sample data."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from scenes.types import SampleData
from llm_pipeline_old.config import ExperimentConfig, VariantConfig, load_config
from llm_pipeline_old.prompting.builder import PromptBuilder
from llm_pipeline_old.prompting.formatting import output_instructions, response_schema
from llm_pipeline_old.prompting.loaders import ActionSetLoader, SystemPromptLoader
from llm_pipeline_old.run_loader import load_prompt
from llm_pipeline_old.types import LoadedSample, ModelResult
from llm_pipeline_old.validation import compare_output
from llm_pipeline_old.writer import ExperimentWriter

RESOURCES = Path(__file__).resolve().parents[3] / "experiments"
FIELDS = (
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
)


class ShortActionPromptTests(unittest.TestCase):
    """Keep model prompts small while retaining validated, frozen contracts."""

    def setUp(self):
        """Create isolated local resources. Args: None. Returns: None."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.resources = self.root / "resources"
        self.actions = self.resources / "actions"
        self.schemas = self.actions / "schemas"
        self.schemas.mkdir(parents=True)
        systems = self.resources / "system_prompts"
        systems.mkdir()
        (systems / "synthetic.md").write_text(
            "Return a synthetic action label.", encoding="utf-8"
        )
        self.schema = {
            "type": "object",
            "additionalProperties": False,
            "required": ["action"],
            "properties": {"action": {"type": "string", "enum": ["WAIT"]}},
        }
        self.schema_path = self.schemas / "contract.json"
        self.schema_path.write_text(json.dumps(self.schema), encoding="utf-8")
        directory = self.root / "sample"
        directory.mkdir()
        self.sample = LoadedSample(
            "synthetic_short",
            directory,
            SampleData({"objects": []}, {}, {}),
            None,
            {"sample_id": "synthetic_short"},
        )
        self.loader = ActionSetLoader(self.actions)

    def write_action(self, **updates):
        """Write one temporary contract. Args: updates replace metadata. Returns: None."""
        document = {
            "id": "synthetic",
            "text": "action: WAIT",
            "response_schema_file": "schemas/contract.json",
        }
        document.update(updates)
        (self.actions / "synthetic.yaml").write_text(
            yaml.safe_dump(document), encoding="utf-8"
        )

    def test_external_schema_loads_relative_to_its_action_file(self):
        """Resolve local resources into the action document. Args: None. Returns: None."""
        (self.schemas / "internal.json").symlink_to(self.schema_path)
        for pointer in ["schemas/contract.json", "schemas/internal.json"]:
            with self.subTest(pointer=pointer):
                self.write_action(response_schema_file=pointer)
                loaded = self.loader.load("synthetic")
                self.assertEqual(loaded.document["response_schema"], self.schema)
                self.assertEqual(loaded.document["response_schema_file"], pointer)
                self.assertEqual(response_schema(loaded, ()), self.schema)

    def test_exactly_one_schema_source_is_required(self):
        """Reject missing and ambiguous schema sources. Args: None. Returns: None."""
        for sources in [
            {},
            {
                "response_schema": self.schema,
                "response_schema_file": "schemas/contract.json",
            },
            {"response_schema": None, "response_schema_file": "schemas/contract.json"},
            {"response_schema": self.schema, "response_schema_file": None},
        ]:
            with self.subTest(sources=sources):
                document = dict(id="synthetic", text="action: WAIT", **sources)
                (self.actions / "synthetic.yaml").write_text(
                    yaml.safe_dump(document), encoding="utf-8"
                )
                with self.assertRaises(ValueError):
                    self.loader.load("synthetic")

    def test_external_schema_path_must_be_a_nonempty_relative_string(self):
        """Reject invalid schema path values. Args: None. Returns: None."""
        for value in [None, True, 17, [], {}, "", "   "]:
            with self.subTest(value=value):
                self.write_action(response_schema_file=value)
                with self.assertRaises(ValueError):
                    self.loader.load("synthetic")

    def test_schema_file_cannot_escape_action_directory(self):
        """Reject absolute, traversal and escaped symlink paths. Args: None. Returns: None."""
        outside = self.root / "outside.json"
        outside.write_text(json.dumps(self.schema), encoding="utf-8")
        (self.schemas / "escape.json").symlink_to(outside)
        for value in [
            str(outside.resolve()),
            "../../outside.json",
            "schemas/../../../outside.json",
            "schemas/escape.json",
        ]:
            with self.subTest(path=value):
                self.write_action(response_schema_file=value)
                with self.assertRaises(ValueError):
                    self.loader.load("synthetic")

    def test_missing_or_malformed_schema_files_fail(self):
        """Retain early schema diagnostics. Args: None. Returns: None."""
        self.write_action(response_schema_file="schemas/missing.json")
        with self.assertRaises((ValueError, OSError)):
            self.loader.load("synthetic")
        self.write_action()
        for content in [
            "",
            "{",
            "[]",
            "null",
            "true",
            '{"type":"array"}',
            '{"type":"object","properties":{},"required":[]}',
        ]:
            with self.subTest(content=content):
                self.schema_path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.loader.load("synthetic")

    def test_short_literal_instructions_are_used_without_schema_serialization(self):
        """Use exactly the configured model instruction. Args: None. Returns: None."""
        instruction = 'Return only JSON: {"action":"WAIT"}.'
        self.write_action(output_instructions=instruction)
        loaded = self.loader.load("synthetic")
        self.assertEqual(output_instructions(loaded, self.sample.data), instruction)
        self.assertEqual(response_schema(loaded, ()), self.schema)

    def test_invalid_short_instruction_values_are_rejected(self):
        """Do not silently discard malformed instructions. Args: None. Returns: None."""
        for value in [None, True, 17, [], {}, "", "\n  "]:
            with self.subTest(value=value):
                self.write_action(output_instructions=value)
                with self.assertRaises(ValueError):
                    self.loader.load("synthetic")

    def test_inline_schema_and_schema_rendering_fallbacks_still_work(self):
        """Retain both previous serialization formats. Args: None. Returns: None."""
        for compact in [False, True]:
            document = {
                "id": "synthetic",
                "text": "action: WAIT",
                "response_schema": self.schema,
                "compact_schema": compact,
            }
            (self.actions / "synthetic.yaml").write_text(
                yaml.safe_dump(document), encoding="utf-8"
            )
            loaded = self.loader.load("synthetic")
            instruction = output_instructions(loaded, self.sample.data)
            prefix = "Return only valid JSON matching this schema:\n"
            self.assertTrue(instruction.startswith(prefix))
            rendered = instruction[len(prefix) :]
            self.assertEqual(json.loads(rendered), self.schema)
            self.assertEqual("\n" not in rendered, compact)

    def test_resolved_schema_is_frozen_in_provenance_and_saved_validation(self):
        """Saved runs do not depend on a mutable schema file. Args: None. Returns: None."""
        self.write_action(output_instructions='Return only JSON with an "action" code.')
        variant = VariantConfig(
            "short", "full_json_v1", "synthetic", "synthetic", False
        )
        prompt = PromptBuilder(self.resources).build(self.sample, variant)
        action_document = prompt.provenance["action_document"]
        self.assertEqual(action_document["response_schema"], self.schema)
        self.assertEqual(
            action_document["response_schema_file"], "schemas/contract.json"
        )
        encoded = json.dumps(
            action_document, ensure_ascii=False, indent=2, allow_nan=False
        ).encode()
        self.assertEqual(
            prompt.provenance["actions_sha256"], hashlib.sha256(encoded).hexdigest()
        )
        changed = deepcopy(self.schema)
        changed["properties"]["action"]["enum"].append("STOP")
        self.schema_path.write_text(json.dumps(changed), encoding="utf-8")
        config = ExperimentConfig(self.resources, (variant,))
        root, saved = ExperimentWriter().prepare(
            self.sample, (prompt,), config, "short_run"
        )
        self.schema_path.unlink()
        restored = load_prompt(root, variant.id)
        self.assertEqual(restored, saved[0])
        self.assertEqual(restored.response_schema, self.schema)
        for action, valid in [("WAIT", True), ("STOP", False)]:
            with self.subTest(action=action):
                result = ModelResult(
                    "synthetic", "ok", json.dumps({"action": action}), 0.0
                )
                self.assertEqual(
                    compare_output(result, restored, None)["output_schema_valid"], valid
                )

    def test_v3_model_controls_are_small_and_keep_the_code_grammar(self):
        """Budget instructions without a tokenizer dependency. Args: None. Returns: None."""
        actions = ActionSetLoader(RESOURCES / "actions").load("semantic_maneuvers_v3")
        system = SystemPromptLoader(RESOURCES / "system_prompts").load(
            "semantic_advisor_v3"
        )
        controls = "\n".join(
            (
                system.text,
                actions.document["text"],
                output_instructions(actions, self.sample.data),
            )
        )
        self.assertLess(len(controls), 6000)
        self.assertNotIn("$defs", controls)
        self.assertNotIn("additionalProperties", controls)
        for field in FIELDS:
            with self.subTest(field=field):
                self.assertIn(field, controls)
        for code in [
            "UNKNOWN_",
            "PROBABLY_",
            "TURN_LANE_",
            "DRIVING_LANE",
            "CANDIDATE",
            "ACTOR_CHECK",
            "NO_SPACE",
            "BLOCKED",
            "RESTRICTED",
            "ROUTE_MISMATCH",
            "CONFLICT",
            "PRIORITY",
            "NOT_NEEDED",
            "NO_PATH_EVIDENCE",
        ]:
            with self.subTest(code=code):
                self.assertIn(code, controls)


if __name__ == "__main__":
    unittest.main()
