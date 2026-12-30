"""Behavioral coverage for the explicitly enabled balanced scene profile."""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scenes import (
    AnalysisConfig,
    PipelineConfig,
    SampleWriter,
    ScenePipeline,
    SceneSource,
)
from scenes.config import StoppedVehicleConfig, load_config
from scenes.extraction.helpers import array
from scenes.extraction.registry import ExtractorRegistry
from scenes.tests.fixtures import (
    SyntheticExtractor,
    ego_update,
    object_update,
    recording,
)
from scenes.tests.test_timestamp_sampling import ControlledReader
from scenes.types import (
    BagMessage,
    EpisodeEvent,
    SceneState,
    SceneWindow,
    TriggerResult,
)

NOW = 10_000_000_000


class BalancedSelectionTests(unittest.TestCase):
    """Run the normal analysis and exporter against deliberate actor layouts."""

    def setUp(self):
        """Create private provenance and use already-extracted synthetic messages."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        path = self.root / "fixture.mcap"
        path.write_bytes(b"synthetic provenance")
        self.source = SceneSource("balanced-fixture", (path,))
        self.config = PipelineConfig(
            require_camera=False,
            stopped=StoppedVehicleConfig(min_stationary_duration_s=0.0),
        )

    def pipeline(self, config=None, *, plots=False):
        """Keep production processing and replace only the fixture extractor."""
        return ScenePipeline(
            config or self.config,
            ExtractorRegistry((SyntheticExtractor(),)),
            plots=plots,
        )

    def config_for(self, budget=12, quota=4):
        """Opt in explicitly; all trigger and timing parameters remain identical."""
        return replace(
            self.config,
            analysis=replace(
                self.config.analysis,
                selection_policy="balanced",
                max_selected_objects=budget,
                context_object_quota=quota,
            ),
        )

    def sample(self, actors, config=None, *, include_ego=True):
        """Request a sample at one real receipt instant, without a trigger shortcut."""
        updates = (ego_update(NOW), actors) if include_ego else (actors,)
        messages = [BagMessage("/synthetic", "synthetic", NOW, 0, updates)]
        with patch(
            "scene_pipeline.pipeline.BagReader",
            side_effect=lambda source: ControlledReader(source, messages),
        ):
            return self.pipeline(config).sample_at(self.source, timestamp_ns=NOW)

    @staticmethod
    def selected_tracks(sample):
        """Return selected identity membership independent of observation ordering."""
        return set(sample.manifest["object_id_map"].values())

    def test_legacy_remains_unbounded_and_has_no_new_selection_metadata(self):
        """Default settings do not activate the budget or the new pedestrian rule."""
        actors = object_update(
            NOW,
            positions=[(5 + i, 0, 0) for i in range(14)] + [(0, 8, 0)],
            labels=[1] * 14 + [7],
        )
        sample = self.sample(actors)
        self.assertEqual(len(sample.data.objects), 14)
        self.assertNotIn("object_selection", sample.data.quality)
        self.assertTrue(all(obj["class"] == "CAR" for obj in sample.data.objects))

    def test_side_pedestrian_is_included_without_changing_direct_corridor_actor(self):
        """A close lateral actor survives even outside the old front sector."""
        actors = object_update(
            NOW,
            positions=((15, 0, 0), (0, 8, 0)),
            identities=["corridor-car", "side-ped"],
            labels=[1, 7],
        )
        sample = self.sample(actors, self.config_for())
        self.assertEqual(self.selected_tracks(sample), {"corridor-car", "side-ped"})
        self.assertIn(
            "balanced_nearby_context", sample.data.objects[1]["relevance"]["reasons"]
        )
        quality = sample.data.quality["object_selection"]
        self.assertEqual(quality["direct_selected_count"], 1)
        self.assertEqual(quality["context_selected_count"], 1)
        self.assertEqual(quality["omitted_count"], 0)

    def test_dense_direct_actors_leave_reserved_regional_context(self):
        """Nearby parkers do not consume every slot before rear/side actors appear."""
        positions = [(5 + i, 0, 0) for i in range(10)]
        positions += [(0, 8, 0), (1, -8, 0), (-10, 8, 0), (20, 8, 0)]
        identities = [f"corridor-{i}" for i in range(10)] + [
            "left-ped",
            "right-bike",
            "rear-car",
            "front-context",
        ]
        actors = object_update(
            NOW,
            positions=positions,
            identities=identities,
            labels=[1] * 10 + [7, 6, 1, 1],
        )
        sample = self.sample(actors, self.config_for())
        selected = self.selected_tracks(sample)
        self.assertTrue(
            {"left-ped", "right-bike", "rear-car", "front-context"} <= selected
        )
        self.assertEqual(len(selected), 12)
        quality = sample.data.quality["object_selection"]
        self.assertEqual(quality["direct_selected_count"], 8)
        self.assertEqual(quality["context_selected_count"], 4)
        self.assertEqual(quality["eligible_count"], 14)
        self.assertEqual(quality["omitted_count"], 2)

    def test_unused_context_slots_are_filled_by_direct_actors(self):
        """The quota is a reservation when context exists, not wasted capacity."""
        actors = object_update(NOW, positions=[(5 + i, 0, 0) for i in range(15)])
        sample = self.sample(actors, self.config_for())
        quality = sample.data.quality["object_selection"]
        self.assertEqual(quality["selected_count"], 12)
        self.assertEqual(quality["context_selected_count"], 0)

    def test_full_context_quota_still_retains_a_direct_trigger_anchor(self):
        """An extreme quota cannot replace every direct actor with nearby context."""
        ego = ego_update(NOW)
        actors = object_update(
            NOW,
            positions=((0, 8, 0), (15, 0, 0), (1, -8, 0), (-10, 8, 0)),
            identities=["anchor", "corridor-car", "right-bike", "rear-ped"],
            labels=[1, 1, 6, 7],
        )
        state = SceneState(NOW, {"ego.motion": ego, "objects.tracked": actors})
        event = EpisodeEvent(
            "confirmed",
            "test-anchor",
            NOW,
            NOW,
            TriggerResult("fixture", "true", ("anchor",)),
        )
        window = SceneWindow(NOW, NOW, (ego, actors), state, event)
        pipeline = self.pipeline(self.config_for(2, 2))
        analysis = pipeline.analyzer.analyze(window, pipeline.history)
        selected = set(map(str, analysis.context.geometry.ids[analysis.relevant]))
        self.assertIn("anchor", selected)
        self.assertEqual(len(selected), 2)
        self.assertEqual(analysis.selection["direct_selected_count"], 1)
        self.assertEqual(analysis.selection["context_selected_count"], 1)

    def test_unused_direct_slots_are_filled_by_context(self):
        """All-context scenes are not artificially limited to four actors."""
        actors = object_update(
            NOW, positions=[(0, 5 + i, 0) for i in range(15)], labels=[7] * 15
        )
        sample = self.sample(actors, self.config_for())
        quality = sample.data.quality["object_selection"]
        self.assertEqual(quality["selected_count"], 12)
        self.assertEqual(quality["direct_selected_count"], 0)

    def test_uuid_ties_and_vulnerable_priority_do_not_depend_on_input_order(self):
        """A tied actor layout produces stable membership after row permutation."""
        ids = ["car-a", "ped-z", "bike-y", "ped-a", "car-z"]
        labels = [1, 7, 6, 7, 1]
        actors = object_update(
            NOW, positions=[(0, 8, 0)] * 5, identities=ids, labels=labels
        )
        reversed_actors = object_update(
            NOW,
            positions=[(0, 8, 0)] * 5,
            identities=list(reversed(ids)),
            labels=list(reversed(labels)),
        )
        first = self.sample(actors, self.config_for(3, 1))
        second = self.sample(reversed_actors, self.config_for(3, 1))
        self.assertEqual(self.selected_tracks(first), {"ped-a", "ped-z", "bike-y"})
        self.assertEqual(self.selected_tracks(first), self.selected_tracks(second))

    def test_invalid_geometry_does_not_fill_an_available_budget_slot(self):
        """An invalid footprint remains observable only as uncertain extra data."""
        actors = object_update(NOW, positions=((15, 0, 0), (0, 8, 0)), labels=[1, 7])
        batch = replace(actors.data, dimensions=array([[4, 2, 1.5], [0, 0, 1.5]], 3))
        sample = self.sample(replace(actors, data=batch), self.config_for())
        self.assertEqual(len(sample.data.objects), 1)
        self.assertEqual(
            sample.data.quality["object_selection"]["excluded_invalid_count"], 1
        )

    def test_valid_empty_observation_is_distinct_from_missing_geometry(self):
        """An empty array has an available zero-actor budget; unknown pose does not."""
        empty = self.sample(object_update(NOW, positions=()), self.config_for())
        self.assertEqual(empty.data.quality["object_selection"]["status"], "available")
        self.assertEqual(empty.data.quality["object_selection"]["selected_count"], 0)
        unknown = self.sample(object_update(NOW), self.config_for(), include_ego=False)
        self.assertEqual(
            unknown.data.quality["object_selection"]["status"], "unavailable"
        )
        self.assertEqual(unknown.data.objects, ())

    def test_budget_metadata_and_schema_survive_export(self):
        """The exporter records why actors were omitted and keeps valid references."""
        actors = object_update(NOW, positions=[(5 + i, 0, 0) for i in range(5)])
        sample = self.sample(actors, self.config_for(3, 1))
        path = SampleWriter(self.root / "samples").write(sample)
        data = json.loads((path / "sample_data.json").read_text())
        quality = data["quality"]["object_selection"]
        self.assertEqual(quality["selected_count"], 3)
        self.assertEqual(quality["omitted_count"], 2)
        self.assertEqual(
            set(data["scene"]["ego_waiting"]["blocking_object_ids"]),
            {obj["id"] for obj in data["scene"]["objects"]},
        )

    def test_new_selection_does_not_change_five_second_confirmation(self):
        """Only the analysis changes; raw trigger events retain their timing."""
        messages = list(recording(6))
        legacy = list(self.pipeline().iter_from_messages(self.source, messages))
        balanced = list(
            self.pipeline(self.config_for()).iter_from_messages(self.source, messages)
        )
        self.assertEqual(
            [s.manifest["confirmation_time_ns"] for s in balanced],
            [s.manifest["confirmation_time_ns"] for s in legacy],
        )
        self.assertEqual(
            balanced[0].manifest["confirmation_time_ns"], str(NOW + 5_000_000_000)
        )

    def test_new_profile_changes_only_analysis_selection_settings(self):
        """The scene-profile comparison retains the existing trigger sensitivity."""
        directory = Path(__file__).resolve().parents[1] / "params"
        old = load_config(directory / "profile_02.yml")
        new = load_config(directory / "profile_balanced_context.yml")
        self.assertEqual(old.stopped, new.stopped)
        self.assertEqual(old.queue, new.queue)
        self.assertEqual(old.observation_duration_s, new.observation_duration_s)
        self.assertEqual(old.tick_s, new.tick_s)
        self.assertEqual(new.analysis.selection_policy, "balanced")
        self.assertEqual(replace(new.analysis, selection_policy="legacy"), old.analysis)

    def test_invalid_policy_or_budget_is_rejected(self):
        """Ambiguous or impossible experimental settings do not silently fall back."""
        for settings in (
            {"selection_policy": "other"},
            {"max_selected_objects": 0},
            {"context_object_quota": 13},
            {"context_object_quota": True},
            {"max_selected_objects": True},
        ):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                AnalysisConfig(**settings)

    def test_relevance_plot_and_scene_share_the_same_budgeted_actors(self):
        """A selected side pedestrian appears in both JSON and relevant geometry."""
        actors = object_update(
            NOW,
            positions=((15, 0, 0), (0, 8, 0), (0, 90, 0)),
            identities=["direct", "near-ped", "distant"],
            labels=[1, 7, 7],
        )
        updates = (ego_update(NOW), actors)
        messages = [BagMessage("/synthetic", "synthetic", NOW, 0, updates)]
        with patch(
            "scene_pipeline.pipeline.BagReader",
            side_effect=lambda source: ControlledReader(source, messages),
        ):
            sample = self.pipeline(self.config_for(), plots=True).sample_at(
                self.source, timestamp_ns=NOW
            )
        labels = [
            text
            for trace in sample.plots["relevant"].data
            if trace.mode == "markers+text"
            for text in trace.text
        ]
        self.assertEqual(set(labels), set(sample.data.object_ids))
        all_labels = [
            text
            for trace in sample.plots["all"].data
            if trace.mode == "markers+text"
            for text in trace.text
        ]
        self.assertEqual(len(all_labels), 3)


if __name__ == "__main__":
    unittest.main()
