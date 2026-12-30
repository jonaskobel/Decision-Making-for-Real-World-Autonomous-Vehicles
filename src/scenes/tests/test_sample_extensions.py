"""Additive sample context without changing legacy sampling or selection."""

from contextlib import contextmanager
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scenes import PipelineConfig, SampleWriter, ScenePipeline, SceneSource
from scenes.config import StoppedVehicleConfig
from scenes.extraction.helpers import array
from scenes.extraction.registry import ExtractorRegistry
from scenes.tests.fixtures import (
    SyntheticExtractor,
    camera_message,
    ego_update,
    object_update,
    recording,
)
from scenes.tests.test_timestamp_sampling import ControlledReader
from scenes.types import BagMessage, ChannelUpdate, Trajectory
from scenes.state.scene_history import SceneHistory
from scenes.types import SceneState
from scenes.output.context import validate_extensions

ORIGIN = 10_000_000_000
SECOND = 1_000_000_000


class SampleExtensionTests(unittest.TestCase):
    """Exercise real context construction and output through public entry points."""

    def setUp(self):
        """Use isolated source provenance and no external recording or model."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = self.root / "fixture.mcap"
        source.write_bytes(b"synthetic source provenance")
        self.source = SceneSource("extensions-fixture", (source,))
        self.config = PipelineConfig(
            require_camera=False,
            stopped=StoppedVehicleConfig(min_stationary_duration_s=0.0),
        )

    def pipeline(self, config=None):
        """Use ordinary sampling with a minimal typed-message fixture producer."""
        return ScenePipeline(
            config or self.config,
            ExtractorRegistry((SyntheticExtractor(),)),
            plots=False,
        )

    @contextmanager
    def readers(self, messages):
        """Patch only the MCAP boundary, leaving temporal/domain logic real."""
        with patch(
            "scene_pipeline.pipeline.BagReader",
            side_effect=lambda source: ControlledReader(source, messages),
        ):
            yield

    def message(self, time_ns, *updates):
        """Wrap already extracted updates in an ordinary recorded envelope."""
        return BagMessage("/synthetic", "synthetic", time_ns, 0, tuple(updates))

    def sample(self, messages, timestamp_ns, config=None):
        """Read a causal timestamp sample without writing files."""
        with self.readers(messages):
            return self.pipeline(config).sample_at(
                self.source, timestamp_ns=timestamp_ns
            )

    def test_additional_side_pedestrian_does_not_change_legacy_selection(self):
        """New all-observed context retains a side actor omitted by old masks."""
        actors = object_update(
            ORIGIN,
            positions=((15, 0, 0), (1, 8, 0)),
            identities=["forward-car", "side-pedestrian"],
            labels=[1, 7],
        )
        sample = self.sample([self.message(ORIGIN, ego_update(ORIGIN), actors)], ORIGIN)
        self.assertEqual(sample.data.object_ids, ("O1",))
        self.assertEqual(sample.data.objects[0]["class"], "CAR")
        self.assertEqual(sample.manifest["object_id_map"], {"O1": "forward-car"})
        extra = {obj["track_id"]: obj for obj in sample.data.extensions["objects"]}
        self.assertEqual(set(extra), {"forward-car", "side-pedestrian"})
        self.assertEqual(extra["forward-car"]["legacy_object_id"], "O1")
        pedestrian = extra["side-pedestrian"]
        self.assertFalse(pedestrian["legacy_selected"])
        self.assertIsNone(pedestrian["legacy_object_id"])
        self.assertTrue(pedestrian["nearby_context"])
        self.assertEqual(pedestrian["class"], "PEDESTRIAN")
        self.assertEqual(pedestrian["relative_position_m"]["left"], 8.0)

    def test_history_preserves_track_identity_when_current_order_changes(self):
        """Historical objects refer to UUIDs and current aliases, not old row IDs."""
        messages = []
        for index in range(61):
            time = ORIGIN + index * 100_000_000
            reversed_order = index >= 30
            ids = ["B", "A"] if reversed_order else ["A", "B"]
            positions = (
                ((20, 0, 0), (15, 0, 0)) if reversed_order else ((15, 0, 0), (20, 0, 0))
            )
            actors = object_update(time, positions=positions, identities=ids)
            messages.append(self.message(time, ego_update(time), actors))
        sample = self.sample(messages, ORIGIN + 6 * SECOND)
        self.assertEqual(sample.manifest["object_id_map"], {"O1": "B", "O2": "A"})
        snapshots = sample.data.extensions["history"]["snapshots"]
        self.assertGreaterEqual(len(snapshots), 2)
        self.assertTrue(
            all(int(row["timestamp_ns"]) < ORIGIN + 6 * SECOND for row in snapshots)
        )
        for snapshot in snapshots:
            actors = {obj["track_id"]: obj for obj in snapshot["objects"]}
            self.assertEqual(actors["A"]["legacy_object_id"], "O2")
            self.assertEqual(actors["B"]["legacy_object_id"], "O1")
            self.assertEqual(actors["A"]["pose"]["position_m"][0], 15.0)

    def test_historical_relative_positions_use_the_historical_ego_pose(self):
        """A stationary world object is not rewritten using the final ego pose."""
        messages = []
        for index in range(41):
            time = ORIGIN + index * 100_000_000
            ego = ego_update(time, speed=1.0)
            ego = replace(
                ego, data=replace(ego.data, position=array([index / 10, 0, 0]))
            )
            messages.append(
                self.message(time, ego, object_update(time, positions=((15, 0, 0),)))
            )
        sample = self.sample(messages, ORIGIN + 4 * SECOND)
        snapshots = sample.data.extensions["history"]["snapshots"]
        first = snapshots[0]
        self.assertEqual(first["ego"]["pose"]["position_m"], [0.0, 0.0, 0.0])
        self.assertEqual(first["objects"][0]["relative_position_m"]["forward"], 15.0)
        self.assertEqual(
            sample.data.scene["objects"][0]["relative_position_m"]["forward"], 11.0
        )

    def test_no_history_is_invented_before_the_start_of_the_recording(self):
        """A first-instant sample has no padded historical scenes."""
        sample = self.sample(list(recording(0)), ORIGIN)
        self.assertEqual(sample.data.extensions["history"]["snapshots"], [])

    def test_same_timestamp_updates_are_complete_in_historical_snapshot(self):
        """Channel delivery order within a complete receipt-time batch is harmless."""
        messages = []
        for index in range(41):
            time = ORIGIN + index * 100_000_000
            messages.append(self.message(time, ego_update(time)))
            messages.append(
                self.message(time, object_update(time, positions=((17, 0, 0),)))
            )
        sample = self.sample(messages, ORIGIN + 4 * SECOND)
        first = sample.data.extensions["history"]["snapshots"][0]
        self.assertEqual(first["objects"][0]["pose"]["position_m"], [17.0, 0.0, 0.0])

    def test_future_received_observation_cannot_rewrite_current_or_history(self):
        """The first lookahead envelope contributes no future coordinates."""
        target = ORIGIN + 4 * SECOND
        messages = list(recording(4))
        messages.append(
            self.message(
                target + 1,
                ego_update(target + 1),
                object_update(target + 1, positions=((999, 0, 0),)),
            )
        )
        sample = self.sample(messages, target)
        self.assertEqual(
            sample.data.extensions["objects"][0]["pose"]["position_m"][0], 15.0
        )
        for snapshot in sample.data.extensions["history"]["snapshots"]:
            self.assertTrue(
                all(obj["pose"]["position_m"][0] != 999 for obj in snapshot["objects"])
            )

    def test_future_source_and_stale_objects_are_not_exported_as_current_facts(self):
        """An array's mere presence does not make its observations admissible."""
        target = ORIGIN + SECOND
        for name, actors in (
            ("future", object_update(target, source_ns=target + SECOND)),
            ("stale", object_update(ORIGIN)),
        ):
            with self.subTest(source=name):
                messages = [self.message(ORIGIN, ego_update(ORIGIN))]
                messages.append(self.message(target, ego_update(target), actors))
                sample = self.sample(messages, target)
                self.assertEqual(sample.data.extensions["objects"], [])
                self.assertEqual(sample.data.scene["objects"], [])
                self.assertNotEqual(
                    sample.data.extensions["sources"]["objects.tracked"]["status"],
                    "available",
                )

    def test_planned_speed_is_separate_from_measured_ego_and_object_speed(self):
        """The nearest valid planning point supplies a distinct intent value."""
        extractor = SyntheticExtractor()
        extractor.provides = (*extractor.provides, "ego.trajectory")
        pipeline = ScenePipeline(
            self.config, ExtractorRegistry((extractor,)), plots=False
        )
        trajectory = Trajectory(
            array([[0.2, 0, 0], [2, 0, 0]], 3),
            array([[0, 0, 0, 1]] * 2, 4),
            array([0, SECOND], dtype="int64"),
            {"longitudinal_velocity_mps": array([0.0, 4.0])},
        )
        planned = ChannelUpdate(
            "ego.trajectory", ORIGIN, ORIGIN, "map", trajectory, "/planner"
        )
        messages = [
            self.message(
                ORIGIN,
                ego_update(ORIGIN, 2.0),
                object_update(ORIGIN, speeds=[1.0]),
                planned,
            )
        ]
        with self.readers(messages):
            sample = pipeline.sample_at(self.source, timestamp_ns=ORIGIN)
        self.assertEqual(sample.data.scene["ego"]["speed_mps"], 2.0)
        self.assertEqual(sample.data.scene["objects"][0]["speed_mps"], 1.0)
        context = sample.data.extensions["planning_context"]
        self.assertEqual(context["planned_speed_mps"], 0.0)
        self.assertAlmostEqual(context["nearest_point_distance_m"], 0.2)

    def test_optional_side_images_do_not_change_five_second_confirmation(self):
        """Side-only timestamps do not alter trigger timing or scene facts."""
        config = replace(self.config, require_camera=True)
        baseline_messages = list(recording(6, config.camera_topic))
        baseline = list(
            self.pipeline(config).iter_from_messages(self.source, baseline_messages)
        )
        side_topic = config.side_camera_topics["front_left"]
        side_messages = [camera_message(ORIGIN - 1, side_topic)]
        side_messages.extend(
            camera_message(ORIGIN + i * 100_000_000 + 33_000_000, side_topic)
            for i in range(61)
        )
        enriched_messages = sorted(
            [*baseline_messages, *side_messages],
            key=lambda message: message.received_ns,
        )
        enriched = list(
            self.pipeline(config).iter_from_messages(self.source, enriched_messages)
        )
        self.assertEqual(len(baseline), 1)
        self.assertEqual(len(enriched), 1)
        self.assertEqual(
            enriched[0].manifest["confirmation_time_ns"], str(ORIGIN + 5 * SECOND)
        )
        self.assertEqual(enriched[0].data.scene, baseline[0].data.scene)
        self.assertEqual(
            enriched[0].manifest["trigger_time_ns"],
            baseline[0].manifest["trigger_time_ns"],
        )

    def test_side_frames_do_not_extend_the_legacy_timestamp_sampling_bounds(self):
        """A side image beyond the primary stream does not create a new decision."""
        side_topic = self.config.side_camera_topics["front_left"]
        messages = [*recording(1), camera_message(ORIGIN + 2 * SECOND, side_topic)]
        with self.readers(messages), self.assertRaises(ValueError):
            self.pipeline().sample_at(self.source, timestamp_ns=ORIGIN + 1_500_000_000)

    def test_writer_persists_side_view_with_metadata_and_keeps_legacy_files(self):
        """Additional images accompany, rather than replace, camera.jpg and scene.json."""
        config = replace(self.config, require_camera=True)
        messages = list(recording(1, config.camera_topic))
        target = ORIGIN + SECOND
        messages.append(
            camera_message(target - 10_000_000, config.side_camera_topics["front_left"])
        )
        messages.sort(key=lambda message: message.received_ns)
        sample = self.sample(messages, target, config)
        directory = SampleWriter(self.root / "out").write(sample)
        self.assertTrue((directory / "camera.jpg").is_file())
        self.assertTrue((directory / "camera_front_left.jpg").is_file())
        self.assertEqual(
            json.loads((directory / "scene.json").read_text()),
            json.loads(json.dumps(sample.data.scene)),
        )
        saved = json.loads((directory / "sample_data.json").read_text())
        self.assertEqual(saved, json.loads(json.dumps(sample.data.to_dict())))
        view = saved["extensions"]["cameras"]["front_left"]
        self.assertEqual(view["file"], "camera_front_left.jpg")
        self.assertEqual(view["status"], "available")
        self.assertEqual(
            saved["extensions"]["cameras"]["front_right"]["status"], "missing"
        )

    def test_rich_polygon_and_full_prediction_horizon_are_exported(self):
        """The context keeps actual shape and a six-second path despite a 5s analysis."""
        actors = object_update(ORIGIN)
        points = [[15 + i, 0, 0] for i in range(13)]
        batch = replace(
            actors.data,
            dimensions=array([[0, 0, 1.5]], 3),
            footprint_offsets=array([0, 4], dtype="int64"),
            footprint=array([[-2, -1, 0], [2, -1, 0], [2, 1, 0], [-2, 1, 0]], 3),
            path_owner=array([0, 0], dtype="int64"),
            path_offsets=array([0, 3, 16], dtype="int64"),
            path_step_ns=array([SECOND, SECOND // 2], dtype="int64"),
            path_confidence=array([0.2, 0.9]),
            path_position=array([[15, 0, 0]] * 3 + points, 3),
            path_orientation=array([[0, 0, 0, 1]] * 16, 4),
            attributes={
                "shape_type": array([2]),
                "existence_probability": array([0.8]),
            },
        )
        sample = self.sample(
            [self.message(ORIGIN, ego_update(ORIGIN), replace(actors, data=batch))],
            ORIGIN,
        )
        obj = sample.data.extensions["objects"][0]
        self.assertEqual(obj["shape"]["dimensions_m"], [0, 0, 1.5])
        self.assertEqual(len(obj["shape"]["footprint_object_m"]), 4)
        self.assertEqual(obj["existence_probability"], 0.8)
        self.assertEqual(obj["classifications"][0]["probability"], 1.0)
        self.assertEqual(obj["prediction"]["confidence"], 0.9)
        self.assertEqual(obj["prediction"]["horizon_s"], 6.0)
        self.assertEqual(obj["prediction"]["endpoint_m"], [27, 0, 0])
        self.assertEqual(sample.data.scene["analysis"]["horizon_s"], 5.0)

    def test_history_precedes_the_unchanged_five_second_window(self):
        """Extra context retains earlier observations without extending the plot window."""
        target = ORIGIN + 10 * SECOND
        sample = self.sample(list(recording(10)), target)
        self.assertEqual(
            sample.manifest["observation_start_ns"], str(target - 5 * SECOND)
        )
        snapshots = sample.data.extensions["history"]["snapshots"]
        self.assertLess(int(snapshots[0]["timestamp_ns"]), target - 5 * SECOND)
        self.assertEqual(snapshots[0]["objects"][0]["track_id"], "track-0")

    def test_history_count_and_age_are_bounded_without_mutating_old_states(self):
        """A bounded observer releases old states and has no future padding."""
        history = SceneHistory(4.0, 2.0, 2)
        first = None
        for index in range(7):
            time = ORIGIN + index * SECOND
            state = SceneState(time, {"objects.tracked": object_update(time)})
            if first is None:
                first = state
            history.observe(state)
        states = history.snapshots(ORIGIN + 7 * SECOND)
        self.assertEqual(
            [state.timestamp_ns for state in states],
            [ORIGIN + 4 * SECOND, ORIGIN + 6 * SECOND],
        )
        self.assertEqual(first.channels["objects.tracked"].source_ns, ORIGIN)
        self.assertEqual(history.snapshots(ORIGIN + 20 * SECOND), ())

    def test_extension_validation_rejects_invalid_and_nonfinite_payloads(self):
        """Malformed saved extensions cannot be mistaken for valid experimental facts."""
        for value in ([], {"schema_version": "unknown"}, {"x": float("nan")}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_extensions(value)

    def test_missing_image_bytes_cannot_produce_a_completed_export(self):
        """Image metadata must agree with the actual optional side assets."""
        target = ORIGIN + SECOND
        side = self.config.side_camera_topics["front_left"]
        messages = sorted(
            [*recording(1), camera_message(target, side)],
            key=lambda message: message.received_ns,
        )
        sample = self.sample(messages, target)
        writer = SampleWriter(self.root / "invalid")
        with self.assertRaises(ValueError):
            writer.write(replace(sample, images_jpeg={}))
        self.assertFalse(writer.directory.exists())


if __name__ == "__main__":
    unittest.main()
