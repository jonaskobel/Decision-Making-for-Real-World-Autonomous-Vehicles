"""Check the v2 action contract and the presentation of observed history."""

from dataclasses import replace
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from llm_pipeline_old.config import load_config
from llm_pipeline_old.prompting.builder import PromptBuilder
from llm_pipeline_old.tests.test_context_templates import (
    NOW,
    RESOURCES,
    pose,
    sample_data,
    snapshot,
)
from llm_pipeline_old.types import LoadedSample
from llm_pipeline_old.validation import schema_errors

VERSIONS = ("compact_history_v2", "balanced_context_v2", "structured_history_v2")


class ContextTemplateV2Tests(unittest.TestCase):
    """Exercise the registered v2 variants through the real prompt builder."""

    def setUp(self):
        """Create a fresh selected scene and placeholder image for each test."""
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        image = directory / "camera.jpg"
        Image.new("RGB", (4, 4)).save(image)
        self.sample = LoadedSample(
            "context-test-v2", directory, sample_data(), image, {}
        )
        self.builder = PromptBuilder(RESOURCES)

    def build(self, version=VERSIONS[0], data=None):
        """Return the preview configuration and its rendered prompt."""
        config = load_config(RESOURCES / "configs" / f"{version}.yaml")
        sample = self.sample if data is None else replace(self.sample, data=data)
        return config, self.builder.build(sample, config.variants[0])

    def history(self, text):
        """Return the observed history section preceding the separate prediction block."""
        heading = re.search(r"(?m)^(?:\d+\. )?HISTORY$", text)
        prediction = re.search(r"(?m)^(?:\d+\. )?PREDICTION$", text)
        self.assertIsNotNone(heading)
        self.assertIsNotNone(prediction)
        self.assertLess(heading.end(), prediction.start())
        return text[heading.end() : prediction.start()]

    def test_variants_share_versioned_action_contract_with_bound_current_ids(self):
        """All v2 variants use a single halt action and the same current ID binding."""
        old_schema = self.build("compact_history_v1")[1].response_schema
        old_actions = set(old_schema["properties"]["action"]["enum"])
        self.assertTrue({"STOP", "WAIT"} <= old_actions)
        self.assertTrue({"HALT", "ABSTAIN"}.isdisjoint(old_actions))
        v2_actions = (old_actions - {"STOP", "WAIT"}) | {"HALT", "ABSTAIN"}
        schemas = []
        for version in VERSIONS:
            with self.subTest(version=version):
                config, prompt = self.build(version)
                self.assertEqual(config.models, ())
                self.assertEqual(prompt.image, self.sample.image)
                schema = prompt.response_schema
                fields = {"action", "supporting_object_ids", "reason"}
                self.assertEqual(set(schema["required"]), fields)
                self.assertEqual(
                    set(schema["properties"]["action"]["enum"]),
                    v2_actions,
                )
                self.assertNotRegex(prompt.text, r"\b(?:STOP|WAIT)\b")
                response = {
                    "action": "HALT",
                    "supporting_object_ids": ["O7"],
                    "reason": "The obstruction requires a stop.",
                }
                self.assertFalse(schema_errors(response, schema))
                response["supporting_object_ids"] = ["O1"]
                self.assertTrue(schema_errors(response, schema))
                schemas.append(schema)
        self.assertTrue(all(schema == schemas[0] for schema in schemas))

    def test_history_groups_earlier_positions_by_current_id(self):
        """History uses one actor row, actual snapshot ages and the current ego frame."""
        data = self.sample.data
        data.extensions["history"]["snapshots"][1] = snapshot(NOW - 2_200_000_000, 11)
        for version in (VERSIONS[0], VERSIONS[2]):
            with self.subTest(version=version):
                _, prompt = self.build(version)
                history = self.history(prompt.text)
                self.assertNotRegex(history, r"\b(?:O1|same-track-uuid)\b")
                self.assertEqual(len(re.findall(r"\bO7\b", history)), 1)
                self.assertRegex(
                    history,
                    r"\bO7\b.*\b4(?:\.0+)?\s*s.*\b8\s*m\s+ahead\b"
                    r".*\b2\.2\s*s.*\b7\s*m\s+ahead\b",
                )

    def test_balanced_only_variant_omits_history(self):
        """The object-selection variant renders current context and distinct predictions."""
        _, prompt = self.build(VERSIONS[1])
        self.assertRegex(prompt.text, r"(?m)^(?:\d+\. )?EGO NOW$")
        self.assertRegex(prompt.text, r"(?m)^(?:\d+\. )?PREDICTION$")
        self.assertNotRegex(prompt.text, r"(?m)^(?:\d+\. )?HISTORY$")

    def test_unavailable_current_object_source_is_distinct_from_an_empty_observation(
        self,
    ):
        """An absent source cannot be represented as a measured empty scene."""
        data = self.sample.data
        data.scene["objects"] = []
        data.extensions["objects"] = []
        source = {"status": "unavailable", "reason": "stale"}
        data.extensions["sources"] = {"objects.tracked": source}
        self.assertIn(
            "Current tracked-object source unavailable.", self.build(data=data)[1].text
        )
        source["status"] = "available"
        self.assertIn("Showing 0 of 0 tracked objects.", self.build(data=data)[1].text)

    def test_nearby_only_actor_stays_visible_in_current_context(self):
        """The history budget still leaves selected nearby pedestrians visible now."""
        data = self.sample.data
        data.scene["objects"].append(
            {
                "id": "O8",
                "class": "PEDESTRIAN",
                "speed_mps": 2.0,
                "relative_position_m": {"forward": -1.0, "left": 3.0},
                "relevance": {"reasons": ["nearby_maneuver_context"]},
            }
        )
        data.extensions["objects"].append(
            {
                "track_id": "nearby-track",
                "legacy_object_id": "O8",
                "corridor_overlap": False,
            }
        )
        data.extensions["history"]["snapshots"][0]["objects"].append(
            {
                "track_id": "nearby-track",
                "legacy_object_id": "O2",
                "pose": pose(2),
                "speed_mps": 2.0,
            }
        )
        _, prompt = self.build(VERSIONS[2])
        self.assertIn("O8 PEDESTRIAN", prompt.text)
        self.assertNotRegex(self.history(prompt.text), r"\bO8\b")

    def test_history_distinguishes_unavailable_source_from_unseen_track(self):
        """A future-received object message and an eligible empty observation differ."""
        old, recent = self.sample.data.extensions["history"]["snapshots"]
        old["sources"]["objects.tracked"]["received_time_ns"] = str(NOW)
        recent["objects"] = []
        history = self.history(self.build()[1].text).lower()
        self.assertIn("object source unavailable", history)
        self.assertIn("track not observed", history)
        self.assertNotRegex(history, r"\b(?:7|8)\s*m\s+ahead\b")

    def test_history_keeps_observed_speed_when_position_is_unknown(self):
        """An unusable position frame cannot erase the same record's measured speed."""
        for ego_frame, actor_frame in (("map", "sensor"), ("base_link", "base_link")):
            with self.subTest(ego_frame=ego_frame, actor_frame=actor_frame):
                data = sample_data()
                data.extensions["ego"]["pose"] = pose(4, frame=ego_frame)
                old = data.extensions["history"]["snapshots"][0]["objects"][0]
                old["pose"] = pose(123456, frame=actor_frame)
                old["speed_mps"] = 3.5
                history = self.history(self.build(data=data)[1].text).lower()
                self.assertRegex(history, r"\bposition (?:unknown|unavailable)\b")
                self.assertRegex(history, r"\b3\.5\s*m/s\b")
                self.assertNotIn("123456", history)


if __name__ == "__main__":
    unittest.main()
