"""Controlled context prompts preserve identity, timing, geometry and contracts."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from llm_pipeline_old.config import VariantConfig, load_config
from llm_pipeline_old.prompting.builder import PromptBuilder
from llm_pipeline_old.prompting.templates.context_facts import (
    actor_text,
    duration,
    selected_actors,
)
from llm_pipeline_old.prompting.templates.context_history import (
    choose_snapshots,
    history_records,
)
from llm_pipeline_old.types import LoadedSample
from scenes.types import SampleData

RESOURCES = Path(__file__).resolve().parents[3] / "experiments"
NOW = 10_000_000_000
NAMES = ("compact_history_v1", "balanced_context_v1", "structured_history_v1")


def pose(x, frame="map"):
    """Make an explicitly framed pose for a geometric example."""
    return {
        "frame_id": frame,
        "position_m": [x, 1, 0],
        "orientation_xyzw": [0, 0, 0, 1],
    }


def snapshot(time_ns, x):
    """Old aliases deliberately differ; UUID is the only valid association."""
    return {
        "timestamp_ns": str(time_ns),
        "age_s": (NOW - time_ns) / 1e9,
        "ego": {"speed_mps": 1.0, "pose": pose(0)},
        "objects": [
            {
                "track_id": "same-track-uuid",
                "legacy_object_id": "O1",
                "pose": pose(x),
                "speed_mps": 1.0,
            }
        ],
        "sources": {
            "objects.tracked": {
                "status": "available",
                "source_time_ns": str(time_ns),
                "received_time_ns": str(time_ns),
            }
        },
    }


def sample_data():
    """Current ego moved to x4; historical world positions must be transformed."""
    scene = {
        "decision_time_ns": str(NOW),
        "traffic_signal": {"state": None, "associated_with_ego": False},
        "objects": [
            {
                "id": "O7",
                "class": "CAR",
                "speed_mps": 0.0,
                "relative_position_m": {"forward": 6.0, "left": 0.0},
                "relevance": {"reasons": ["occupies_reference_corridor"]},
            }
        ],
    }
    ego = {
        "status": "available",
        "pose_valid": True,
        "pose": pose(4),
        "speed_mps": 0.0,
        "motion_state": "stopped",
        "stationary_for_s": 12.399,
        "stationary_speed_threshold_mps": 0.5,
    }
    actor = {
        "track_id": "same-track-uuid",
        "legacy_object_id": "O7",
        "corridor_overlap": True,
        "stationary_for_s": 12.399,
        "longitudinal_velocity_mps": 0.0,
        "lateral_velocity_mps": 0.0,
        "predicted_conflict": None,
        "prediction": {
            "source_time_ns": str(NOW),
            "confidence": 0.7,
            "horizon_s": 3.0,
            "endpoint_relative_m": {"forward": 6, "left": 0},
        },
    }
    hidden = {
        "track_id": "hidden-track",
        "legacy_object_id": None,
        "class": "BUS",
        "pose": pose(123456),
    }
    extensions = {
        "schema_version": "1.0",
        "decision_time_ns": str(NOW),
        "ego": ego,
        "planning_context": {
            "status": "available",
            "planned_speed_mps": 0.0,
            "nearest_point_distance_m": 0.2,
        },
        "objects": [actor, hidden],
        "history": {
            "snapshots": [
                snapshot(NOW - 4_000_000_000, 12),
                snapshot(NOW - 2_000_000_000, 11),
            ]
        },
    }
    return SampleData(scene, {}, {}, extensions)


class ContextTemplateTests(unittest.TestCase):
    """Run complete prompt building, not just implementation-shaped string fixtures."""

    def setUp(self):
        """Use a temporary front image without requiring ROS or model weights."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        directory = Path(self.temp.name)
        image = directory / "camera.jpg"
        Image.new("RGB", (4, 4)).save(image)
        self.sample = LoadedSample("context-test", directory, sample_data(), image, {})
        self.builder = PromptBuilder(RESOURCES)

    def build(self, name="compact_history_v1", data=None):
        """Render one selected experiment with the same system/actions/image."""
        config = load_config(RESOURCES / "configs" / f"{name}.yaml")
        sample = self.sample if data is None else replace(self.sample, data=data)
        return self.builder.build(sample, config.variants[0])

    def test_three_configs_use_one_bound_output_contract_without_models(self):
        """The three demos vary representation/selection, not action meanings."""
        contracts = []
        for name in NAMES:
            config = load_config(RESOURCES / "configs" / f"{name}.yaml")
            self.assertEqual(config.models, ())
            prompt = self.build(name)
            self.assertEqual(prompt.image, self.sample.image)
            schema = prompt.response_schema
            self.assertEqual(
                set(schema["required"]), {"action", "supporting_object_ids", "reason"}
            )
            self.assertEqual(schema["properties"]["reason"]["maxLength"], 200)
            self.assertEqual(
                schema["properties"]["supporting_object_ids"]["items"]["enum"], ["O7"]
            )
            contracts.append(schema)
        self.assertTrue(all(item == contracts[0] for item in contracts))

    def test_only_current_selected_objects_are_rendered(self):
        """An unselected rich context record does not silently enter a prompt."""
        text = self.build().text
        for hidden in ("hidden-track", "same-track-uuid", "123456", "BUS", "O1:"):
            self.assertNotIn(hidden, text)
        self.assertIn("O7 CAR", text)
        self.assertIn("not_in_prompt=1", text)

    def test_history_joins_uuid_and_compensates_ego_motion(self):
        """Historical positions use current ego, not old aliases or old ego origin."""
        records = history_records(self.sample.data, selected_actors(self.sample.data))
        self.assertEqual([row["age_s"] for row in records], [4.0, 2.0])
        self.assertEqual([row["objects"][0]["id"] for row in records], ["O7", "O7"])
        self.assertEqual(
            [row["objects"][0]["position"]["forward"] for row in records], [8.0, 7.0]
        )
        self.assertEqual(
            [row["objects"][0]["position"]["left"] for row in records], [0.0, 0.0]
        )

    def test_history_retains_actual_age_instead_of_claiming_exact_grid(self):
        """An observed t-2.2s state is labelled by 2.2s, not silently interpolated."""
        data = deepcopy(self.sample.data)
        data.extensions["history"]["snapshots"][1]["timestamp_ns"] = str(
            NOW - 2_200_000_000
        )
        self.assertIn("age=2.2s", self.build(data=data).text)

    def test_unrelated_or_future_snapshots_are_not_used_to_pad_history(self):
        """First moments and distant observations remain explicit missing slots."""
        snapshots = [snapshot(NOW + 1, 999), snapshot(NOW - 8_000_000_000, 888)]
        chosen = choose_snapshots(snapshots, NOW)
        self.assertTrue(all(row["snapshot"] is None for row in chosen))
        data = deepcopy(self.sample.data)
        data.extensions["history"]["snapshots"] = snapshots
        text = self.build(data=data).text
        self.assertIn("requested_age=4s: unavailable", text)
        self.assertIn("requested_age=2s: unavailable", text)
        self.assertNotIn("999", text)
        self.assertNotIn("888", text)

    def test_frame_mismatch_never_assumes_an_identity_transform(self):
        """Actual unknown frame links remain unknown, with no false metric position."""
        data = deepcopy(self.sample.data)
        data.extensions["history"]["snapshots"][0]["objects"][0]["pose"] = pose(
            123456, "sensor"
        )
        text = self.build(data=data).text
        self.assertIn("position_unknown=frame_mismatch", text)
        self.assertNotIn("123456", text)

    def test_historical_future_source_cannot_be_presented_as_an_observation(self):
        """Source validity is evaluated at the old scene cutoff, not only NOW."""
        data = deepcopy(self.sample.data)
        row = data.extensions["history"]["snapshots"][0]
        row["sources"]["objects.tracked"]["source_time_ns"] = str(NOW)
        text = self.build(data=data).text
        self.assertIn("O7: not_observed_in_snapshot", text)
        self.assertNotIn("O7: f=8", text)

    def test_future_prediction_source_is_not_a_numeric_hint(self):
        """A prediction already belongs to the current known state or is omitted."""
        data = deepcopy(self.sample.data)
        data.extensions["objects"][0]["prediction"]["source_time_ns"] = str(NOW + 1)
        self.assertIn(
            "numeric_path=unavailable_source_time", self.build(data=data).text
        )

    def test_prediction_horizon_distinguishes_source_age_from_time_remaining(self):
        """A three-second prediction observed half a second ago has 2.5s remaining."""
        data = deepcopy(self.sample.data)
        data.extensions["objects"][0]["prediction"]["source_time_ns"] = str(
            NOW - 500_000_000
        )
        text = self.build(data=data).text
        self.assertIn("observation_age=0.5s", text)
        self.assertIn("horizon_from_observation=3s", text)
        self.assertIn("remaining_horizon=2.5s", text)

    def test_expired_prediction_is_not_described_as_a_future_endpoint(self):
        """An endpoint entirely before NOW cannot become a future movement hint."""
        data = deepcopy(self.sample.data)
        data.extensions["objects"][0]["prediction"]["source_time_ns"] = str(
            NOW - 4_000_000_000
        )
        text = self.build(data=data).text
        self.assertIn("numeric_path=expired", text)
        self.assertNotIn("endpoint_f=6", text)

    def test_current_only_variant_contains_no_historical_section(self):
        """The selection-only comparison does not smuggle in a history change."""
        text = self.build("balanced_context_v1").text
        self.assertNotIn("\nHISTORY\n", text)
        self.assertNotIn("age=4s", text)
        self.assertIn("PREDICTION\n", text)

    def test_compact_and_structured_keep_the_same_measured_actor_facts(self):
        """Formatting alone changes grouping, while actor/history evidence stays equal."""
        compact = self.build().text
        structured = self.build("structured_history_v1").text
        actor = actor_text(selected_actors(self.sample.data)[0])
        self.assertIn(actor, compact)
        self.assertIn(actor, structured)
        self.assertIn("O7: f=8 l=0 speed=1", compact)
        self.assertIn("O7: f=8 l=0 speed=1", structured)
        headings = (
            "1. TASK AND ACTIONS",
            "2. EGO NOW",
            "3. OBJECTS NOW",
            "4. HISTORY",
            "5. PREDICTION",
            "6. OUTPUT",
        )
        offsets = [structured.index(heading) for heading in headings]
        self.assertEqual(offsets, sorted(offsets))

    def test_lower_bound_duration_is_never_rounded_up_by_number_formatting(self):
        """A 12.399s observed bound cannot become a false >=12.4s claim."""
        self.assertEqual(duration(12.399), ">=12.39s")
        self.assertIn("observed_stopped_for>=12.39s", self.build().text)

    def test_missing_extensions_raise_a_clear_error(self):
        """The new experiments require re-exported context rather than invented facts."""
        data = replace(self.sample.data, extensions={})
        with self.assertRaisesRegex(ValueError, "require sample extensions"):
            self.build(data=data)

    def test_resource_compatibility_rejects_an_unrelated_system_prompt(self):
        """The new action protocol is not accidentally combined with old policies."""
        variant = VariantConfig(
            "bad", "compact_history_v1", "semantic_advisor_v1", "context_maneuvers_v1"
        )
        with self.assertRaisesRegex(ValueError, "requires system_prompt"):
            self.builder.build(self.sample, variant)

    def test_prompt_building_does_not_mutate_source_facts(self):
        """Multiple experiment views can safely share one loaded sample."""
        before = deepcopy(self.sample.data.to_dict())
        for name in NAMES:
            self.build(name)
        self.assertEqual(self.sample.data.to_dict(), before)


if __name__ == "__main__":
    unittest.main()
