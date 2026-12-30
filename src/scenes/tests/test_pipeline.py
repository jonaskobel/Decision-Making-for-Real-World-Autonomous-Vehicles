"""Behavior tests covering causal sampling and the complete export path."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

import numpy as np

from scenes import (
    ScenePipeline,
    PipelineConfig,
    StoppedVehicleConfig,
    SceneSource,
    SampleWriter,
    TimeFrame,
)
from scenes.extraction.registry import ExtractorRegistry
from scenes.types import TriggerResult, BagMessage, ChannelUpdate
from scenes.types import SceneWindow, EpisodeEvent
from scenes.io.camera import CameraBuffer
from scenes.io.scene_loader import parse_time
from scenes.trigger.base import TriggerGroup
from scenes.trigger.episodes import EpisodeManager
from scenes.state.store import StateStore
from scenes.state.history import TrackHistory
from scenes.state.sampling import build_context
from scenes.trigger.stopped_vehicle import StoppedVehicleAheadTrigger
from scenes.trigger.vehicle_queue import VehicleQueueTrigger
from scenes.config import QueueConfig
from scenes.tests.fixtures import (
    SyntheticExtractor,
    recording,
    ego_update,
    object_update,
    camera_message,
)


class FixedRule:
    """Controlled rule. Args: name/status/anchors are returned verbatim."""

    requires = ()

    def __init__(self, name, status, anchors=()):
        """Store result. Args: rule metadata. Returns: None."""
        self.name, self.status, self.anchors = name, status, anchors

    def evaluate(self, context):
        """Return fixture. Args: context is unused. Returns: TriggerResult."""
        return TriggerResult(self.name, self.status, self.anchors)


class ExtraChannelRule:
    """Extension fixture. Args: None; requires an independently registered channel."""

    name = "extra"
    requires = ("extra.context",)

    def evaluate(self, context):
        """Read extension data.

        Args: context is the ordinary pipeline context.
        Returns: An unanchored scene-level trigger.
        """
        item = context.state.get("extra.context", 0.5)
        if item is None:
            return TriggerResult(self.name, "unknown")
        return TriggerResult(self.name, "true" if item.data["enabled"] else "false")


class PipelineTests(unittest.TestCase):
    """End-to-end tests with in-memory messages and real output encoding."""

    def setUp(self):
        """Create isolated output/source. Returns: None."""
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        source = self.root / "fixture.mcap"
        source.write_bytes(b"fixture provenance")
        self.source = SceneSource("fixture", (source,))
        self.config = PipelineConfig(
            require_camera=False,
            stopped=StoppedVehicleConfig(min_stationary_duration_s=0.0),
        )

    def tearDown(self):
        """Release temporary artifacts. Returns: None."""
        self.temp.cleanup()

    def pipeline(self, config=None, plots=False):
        """Build fresh engine.

        Args: config optionally overrides defaults; plots enables HTML.
        Returns: Standalone pipeline with synthetic extraction.
        """
        return ScenePipeline(
            config or self.config,
            ExtractorRegistry((SyntheticExtractor(),)),
            plots=plots,
        )

    def test_complete_sample_and_non_overwriting_export(self):
        """A persistent event produces exactly one valid multimodal sample."""
        config = replace(self.config, require_camera=True)
        pipeline = self.pipeline(config, plots=True)
        samples = list(
            pipeline.iter_from_messages(self.source, recording(8, config.camera_topic))
        )
        self.assertEqual(len(samples), 1)
        sample = samples[0]
        self.assertEqual(sample.manifest["confirmation_time_ns"], "15000000000")
        self.assertEqual(sample.summary["ego_waiting"]["blocking_object_id"], "O1")
        self.assertEqual(sample.summary["objects"][0]["stationary_for_s"], 5.0)
        self.assertIsNone(sample.summary["left_lane"]["rear_gap_safe"])
        self.assertIsNone(sample.summary["route"]["direction"])
        self.assertEqual(sample.manifest["camera"]["source_time_ns"], "15000000000")
        writer = SampleWriter(self.root / "out")
        target = writer.write(sample)
        self.assertTrue((target / "scene_all.html").is_file())
        self.assertTrue((target / "scene_relevant.html").is_file())
        self.assertTrue((target / "camera.jpg").is_file())
        json.loads((target / "scene.json").read_text())
        with self.assertRaises(FileExistsError):
            writer.write(sample)

    def test_departure_cancels_window(self):
        """A vehicle moving before confirmation does not produce a sample."""
        pipeline = self.pipeline()
        samples = list(
            pipeline.iter_from_messages(self.source, recording(8, moving_after=3))
        )
        self.assertEqual(samples, [])
        self.assertIn("cancelled", [e["kind"] for e in pipeline.events])

    def test_departure_exactly_at_confirmation_wins(self):
        """All messages at the cutoff are applied before a timer confirms."""
        pipeline = self.pipeline()
        self.assertEqual(
            list(
                pipeline.iter_from_messages(self.source, recording(6, moving_after=5))
            ),
            [],
        )

    def test_confirmation_is_not_rounded_to_tick(self):
        """A deadline between incoming messages is evaluated at its exact time."""
        pipeline = self.pipeline(replace(self.config, observation_duration_s=5.05))
        samples = list(pipeline.iter_from_messages(self.source, recording(6)))
        self.assertEqual(samples[0].manifest["confirmation_time_ns"], "15050000000")

    def test_end_before_deadline(self):
        """A short recording does not fabricate five seconds of evidence."""
        pipeline = self.pipeline()
        self.assertEqual(
            list(pipeline.iter_from_messages(self.source, recording(4))), []
        )
        self.assertEqual(pipeline.events[-1]["kind"], "incomplete")

    def test_gap_invalidates_confirmation(self):
        """Old measurements cannot persist a trigger across a message gap."""
        messages = list(recording(1))
        messages.extend(list(recording(8))[-1:])
        pipeline = self.pipeline()
        self.assertEqual(
            list(pipeline.iter_from_messages(self.source, iter(messages))), []
        )
        self.assertIn("incomplete", [e["kind"] for e in pipeline.events])

    def test_timeframe_warms_history_but_starts_episode_inside(self):
        """Pre-window observations inform history without creating early samples."""
        config = replace(
            self.config, timeframe=TimeFrame(12_000_000_000, 18_000_000_000)
        )
        pipeline = self.pipeline(config)
        samples = list(pipeline.iter_from_messages(self.source, recording(10)))
        self.assertEqual(len(samples), 1)
        self.assertEqual(samples[0].manifest["trigger_time_ns"], "12000000000")
        self.assertEqual(samples[0].manifest["confirmation_time_ns"], "17000000000")
        self.assertEqual(samples[0].summary["objects"][0]["stationary_for_s"], 7.0)

    def test_future_or_stale_images_do_not_complete_sample(self):
        """Image selection observes receipt/source cutoffs and age."""
        camera = CameraBuffer(self.config.camera_topic, 0.5)
        camera.add(camera_message(10_000_000_000, camera.topic, 11_000_000_000))
        self.assertIsNone(camera.select(10_000_000_000))
        camera.add(camera_message(10_100_000_000, camera.topic))
        self.assertEqual(camera.select(10_200_000_000).source_ns, 10_100_000_000)
        self.assertIsNone(camera.select(11_000_000_000))

    def test_schema_rejects_quoted_null_and_negative_speed(self):
        """LLM values have consistent numeric/null types."""
        from scenes.output.summary import validate_summary

        sample = list(self.pipeline().iter_from_messages(self.source, recording(5)))[0]
        summary = json.loads(json.dumps(sample.summary))
        summary["objects"][0]["speed_mps"] = -10
        with self.assertRaises(ValueError):
            validate_summary(summary)
        summary["objects"][0]["speed_mps"] = "null"
        with self.assertRaises((ValueError, TypeError)):
            validate_summary(summary)

    def test_extra_extractor_channel_reaches_rule(self):
        """A new channel is available to a custom trigger without orchestrator edits."""
        pipeline = self.pipeline()
        update = ChannelUpdate("extra.context", 10, 10, "", {"enabled": True})
        pipeline._consume(BagMessage("/synthetic", "synthetic", 10, 0, (update,)))
        self.assertTrue(
            pipeline.store.snapshot(10).get("extra.context").data["enabled"]
        )

    def test_new_channel_can_trigger_full_sample(self):
        """A custom channel/rule can drive the complete pipeline without core edits."""
        registry = ExtractorRegistry((SyntheticExtractor(),))
        group = TriggerGroup("extension", "all", (ExtraChannelRule(),))
        pipeline = ScenePipeline(self.config, registry, (group,), plots=False)
        messages = []
        for message in recording(6, moving_after=0):
            extra = ChannelUpdate(
                "extra.context",
                message.received_ns,
                message.received_ns,
                "",
                {"enabled": True},
            )
            messages.append(replace(message, data=(*message.data, extra)))
        samples = list(pipeline.iter_from_messages(self.source, iter(messages)))
        self.assertEqual(len(samples), 1)
        self.assertEqual(samples[0].manifest["trigger_group"], "extension")
        self.assertEqual(samples[0].summary["objects"][0]["stationary_for_s"], 0.0)

    def test_unlocalized_observation_is_reported_in_selection_quality(self):
        """Unknown relevance stays in analysis and quality, outside prompt objects."""
        pipeline = self.pipeline()
        pipeline.store.update(ego_update(10_000_000_000))
        pipeline.store.update(object_update(10_000_000_000, frame="unavailable"))
        state = pipeline.store.snapshot(10_000_000_000)
        event = EpisodeEvent(
            "confirmed",
            "custom",
            state.timestamp_ns,
            state.timestamp_ns,
            TriggerResult("custom", "true"),
        )
        window = SceneWindow(state.timestamp_ns, state.timestamp_ns, (), state, event)
        analysis = pipeline.analyzer.analyze(window, pipeline.history)
        summary, _ = pipeline.builder.summary.build(window, analysis)
        self.assertEqual(summary["objects"], [])
        self.assertEqual(int(analysis.uncertain.sum()), 1)
        sample = pipeline.builder.build(
            self.source, window, analysis, pipeline.camera, {}
        )
        self.assertEqual(sample.data.objects, ())
        self.assertEqual(sample.data.quality["excluded_uncertain_count"], 1)


class RulesTests(unittest.TestCase):
    """Three-valued groups and per-anchor lifecycle."""

    def test_and_binds_same_object(self):
        """Two unrelated witnesses cannot satisfy an anchored AND."""
        group = TriggerGroup(
            "both",
            "all",
            (FixedRule("a", "true", ("A",)), FixedRule("b", "true", ("B",))),
        )
        self.assertEqual(group.evaluate(None).status, "false")

    def test_unknown_logic(self):
        """Unknown is not true; false dominates conjunction and true disjunction."""
        rules = (FixedRule("a", "true", ("A",)), FixedRule("b", "unknown"))
        self.assertEqual(
            TriggerGroup("all", "all", rules).evaluate(None).status, "unknown"
        )
        self.assertEqual(
            TriggerGroup("any", "any", rules).evaluate(None).status, "true"
        )

    def test_identity_switch_restarts_timer(self):
        """Changing tracks cannot inherit an earlier object's observation duration."""
        manager = EpisodeManager(5, 1)
        manager.update(0, (TriggerResult("rule", "true", ("A",)),))
        events = manager.update(4_000_000_000, (TriggerResult("rule", "true", ("B",)),))
        self.assertEqual({e.kind for e in events}, {"cancelled", "started"})
        self.assertEqual(
            manager.update(5_000_000_000, (TriggerResult("rule", "true", ("B",)),)), ()
        )
        events = manager.update(9_000_000_000, (TriggerResult("rule", "true", ("B",)),))
        self.assertEqual(events[0].kind, "confirmed")

    def test_unknown_does_not_rearm_confirmed_episode(self):
        """Temporary missing data cannot cause duplicate confirmed samples."""
        manager = EpisodeManager(1, 1)
        true = (TriggerResult("rule", "true", ("A",)),)
        manager.update(0, true)
        manager.update(1_000_000_000, true)
        manager.update(2_000_000_000, (TriggerResult("rule", "unknown"),))
        self.assertEqual(manager.update(3_000_000_000, true), ())
        manager.update(4_000_000_000, (TriggerResult("rule", "false"),))
        self.assertEqual(
            manager.update(5_000_000_000, (TriggerResult("rule", "false"),))[0].kind,
            "rearmed",
        )
        self.assertEqual(manager.update(6_000_000_000, true)[0].kind, "started")

    def test_queue_anchor_is_front_vehicle(self):
        """Followers must lie between the anchor and ego, with bounded gaps."""
        config = PipelineConfig()
        store, history = StateStore(), TrackHistory(60, 0.5)
        for item in (
            ego_update(10),
            object_update(10, positions=((30, 0, 0), (20, 0, 0), (10, 0, 0))),
        ):
            store.update(item)
            history.update(item)
        context = build_context(store.snapshot(10), history, config)
        result = VehicleQueueTrigger(QueueConfig(enabled=True)).evaluate(context)
        self.assertEqual(result.anchors, ("track-0",))

    def test_frame_mismatch_and_future_source_are_unknown(self):
        """Missing TF and future source timestamps do not become negative evidence."""
        config = PipelineConfig()
        store, history = StateStore(), TrackHistory(60, 0.5)
        store.update(ego_update(10))
        store.update(object_update(10, frame="unknown_sensor"))
        context = build_context(store.snapshot(10), history, config)
        self.assertEqual(
            StoppedVehicleAheadTrigger(config.stopped).evaluate(context).status,
            "unknown",
        )
        store.update(object_update(11, source_ns=100))
        self.assertIsNone(store.snapshot(11).get("objects.tracked", 0.5))

    def test_exact_iso_nanoseconds(self):
        """Timestamp parsing preserves all nine fractional digits."""
        self.assertEqual(parse_time("1970-01-01T01:00:00.123456789+01:00"), 123456789)
        with self.assertRaises(ValueError):
            parse_time("2026-01-01T00:00:00")


if __name__ == "__main__":
    unittest.main()
