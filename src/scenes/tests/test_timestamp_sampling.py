"""Public timestamp sampling contracts with controlled chronological recordings."""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scenes import (
    PipelineConfig,
    SampleWriter,
    ScenePipeline,
    SceneSource,
    StoppedVehicleConfig,
    TimeFrame,
)
from scenes.extraction.registry import ExtractorRegistry
from scenes.tests.fixtures import (
    SyntheticExtractor,
    camera_message,
    ego_update,
    object_update,
    recording,
)
from scenes.types import BagMessage, ChannelUpdate

ORIGIN = 10_000_000_000


class AuditedExtractor(SyntheticExtractor):
    """Fixture producer recording consumption, with persistent TF support."""

    provides = (*SyntheticExtractor.provides, "transforms.static")

    def __init__(self):
        """Initialize diagnostic receipt timestamps. Returns: None."""
        self.calls = []

    def extract(self, message):
        """Forward typed updates and record one extraction per message."""
        self.calls.append(message.received_ns)
        return super().extract(message)


class ControlledReader:
    """Reader stand-in tracking selections, lookahead and generator closure."""

    def __init__(self, source, messages):
        """Store provenance and messages; initialize observable resource state."""
        self.source = source
        self.messages = messages
        self.closed = False
        self.read = []
        self.selected = None
        self.timeframe = None

    def topics(self):
        """Report actual topics as recorded schema names."""
        return {message.topic: message.type_name for message in self.messages}

    def iter_messages(self, topics, timeframe):
        """Yield selected records and mimic the reader's exclusive end bound."""
        self.selected, self.timeframe = topics, timeframe
        try:
            for message in self.messages:
                if message.topic not in topics:
                    continue
                if (
                    timeframe.end_ns is not None
                    and message.received_ns >= timeframe.end_ns
                ):
                    continue
                self.read.append(message)
                yield message
        finally:
            self.closed = True


class TimestampSamplingTests(unittest.TestCase):
    """Behavioral acceptance tests; real analysis, camera, plots and writer."""

    def setUp(self):
        """Create a temporary provenance file without touching real recordings."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        path = self.root / "fixture.mcap"
        path.write_bytes(b"synthetic provenance")
        self.source = SceneSource("fixture", (path,))
        self.config = PipelineConfig(
            require_camera=False,
            stopped=StoppedVehicleConfig(min_stationary_duration_s=0.0),
        )

    def pipeline(self, config=None, plots=False):
        """Build ordinary services with one diagnostic fixture extractor."""
        extractor = AuditedExtractor()
        pipeline = ScenePipeline(
            config or self.config,
            ExtractorRegistry((extractor,)),
            plots=plots,
        )
        return pipeline, extractor

    @contextmanager
    def readers(self, messages):
        """Patch the public reader boundary and yield per-replay diagnostics."""
        instances = []

        def create(source):
            """Create an independent cursor over the same immutable fixtures."""
            reader = ControlledReader(source, messages)
            instances.append(reader)
            return reader

        with patch("scene_pipeline.pipeline.BagReader", side_effect=create):
            yield instances

    def message(self, time_ns, updates):
        """Wrap typed updates as a selected decoded envelope."""
        return BagMessage("/synthetic", "synthetic", time_ns, 0, tuple(updates))

    def test_sample_without_satisfied_trigger_has_honest_provenance(self):
        """Moving vehicles can be reevaluated without fabricated trigger evidence."""
        pipeline, _ = self.pipeline()
        with self.readers(list(recording(2, moving_after=0))) as readers:
            sample = pipeline.sample_at(
                self.source, timestamp_ns=ORIGIN + 1_000_000_000
            )
        self.assertIsNotNone(sample)
        self.assertEqual(
            sample.data.scene["decision_time_ns"], str(ORIGIN + 1_000_000_000)
        )
        self.assertEqual(sample.data.scene["objects"][0]["speed_mps"], 3.0)
        self.assertEqual(sample.manifest["sampling_mode"], "timestamp")
        self.assertEqual(
            sample.manifest["requested_time_ns"], str(ORIGIN + 1_000_000_000)
        )
        self.assertEqual(sample.manifest["observation_start_ns"], str(ORIGIN))
        for field in ("trigger_time_ns", "confirmation_time_ns", "trigger_group"):
            self.assertIsNone(sample.manifest[field])
        self.assertEqual(tuple(sample.manifest["trigger_anchors"]), ())
        self.assertEqual(sample.manifest["trigger_evidence"], {})
        self.assertNotIn(
            "trigger_anchor", sample.data.scene["objects"][0]["relevance"]["reasons"]
        )
        self.assertEqual(sample.manifest["object_id_map"], {"O1": "track-0"})
        self.assertTrue(readers[0].closed)
        self.assertEqual(list(self.root.iterdir()), list(self.source.paths))

    def test_nanosecond_between_messages_keeps_previous_observation(self):
        """No interpolation or rounding occurs for large epoch nanoseconds."""
        start = 1_800_000_000_000_000_000
        target = start + 123_456_789
        messages = [
            self.message(
                start,
                (ego_update(start), object_update(start, positions=((12, 0, 0),))),
            ),
            self.message(
                target + 1,
                (
                    ego_update(target + 1, 8),
                    object_update(target + 1, positions=((90, 0, 0),)),
                ),
            ),
        ]
        pipeline, extractor = self.pipeline()
        with self.readers(messages) as readers:
            sample = pipeline.sample_at(self.source, timestamp_ns=target)
        self.assertEqual(sample.data.scene["decision_time_ns"], str(target))
        self.assertEqual(sample.data.scene["ego"]["speed_mps"], 0.0)
        self.assertEqual(sample.data.scene["objects"][0]["distance_m"], 12.0)
        self.assertEqual(extractor.calls, [start])
        self.assertEqual(readers[0].read[-1].received_ns, target + 1)
        self.assertTrue(readers[0].closed)

    def test_all_cutoff_messages_and_image_are_used_without_future_leakage(self):
        """Separated channels and a camera at the exact cutoff all participate."""
        target = ORIGIN + 100_000_000
        config = replace(self.config, require_camera=True)
        messages = [
            self.message(ORIGIN, (ego_update(ORIGIN), object_update(ORIGIN))),
            self.message(target, (ego_update(target, 2),)),
            self.message(
                target, (object_update(target, positions=((22, 0, 0),), speeds=[4]),)
            ),
            camera_message(target, config.camera_topic),
            self.message(
                target,
                (
                    ChannelUpdate(
                        "ego.gear", target, target, "", {"name": "DRIVE", "code": 2}
                    ),
                ),
            ),
            self.message(
                target + 1,
                (
                    ego_update(target + 1, 9),
                    object_update(target + 1, positions=((999, 0, 0),)),
                ),
            ),
            camera_message(target + 1, config.camera_topic),
        ]
        pipeline, extractor = self.pipeline(config, plots=True)
        with self.readers(messages):
            sample = pipeline.sample_at(self.source, timestamp_ns=target)
        self.assertEqual(sample.data.scene["ego"], {"speed_mps": 2.0, "gear": "DRIVE"})
        self.assertEqual(sample.data.scene["objects"][0]["distance_m"], 22.0)
        self.assertEqual(sample.manifest["camera"]["received_time_ns"], str(target))
        self.assertIsNotNone(sample.image_jpeg)
        self.assertEqual(extractor.calls, [ORIGIN, target, target, target])
        self.assertEqual(set(sample.plots), {"all", "relevant"})
        for figure in sample.plots.values():
            centres = [trace for trace in figure.data if trace.mode == "markers+text"]
            self.assertEqual([list(trace.x) for trace in centres], [[22.0]])

    def test_required_camera_missing_stale_or_future_returns_none(self):
        """Later receipt, future source and stale images never rescue a sample."""
        target = ORIGIN + 1_000_000_000
        config = replace(self.config, require_camera=True)
        base = list(recording(2))
        cases = {
            "missing": [],
            "stale": [camera_message(ORIGIN, config.camera_topic)],
            "future_source": [camera_message(target, config.camera_topic, target + 1)],
            "later_receipt": [camera_message(target + 1, config.camera_topic)],
        }
        for name, cameras in cases.items():
            with self.subTest(name=name):
                messages = sorted([*base, *cameras], key=lambda item: item.received_ns)
                pipeline, _ = self.pipeline(config)
                with self.readers(messages) as readers:
                    self.assertIsNone(
                        pipeline.sample_at(self.source, timestamp_ns=target)
                    )
                self.assertTrue(readers[0].closed)

    def test_stale_dynamic_channels_remain_unknown(self):
        """A requested instant in a measurement gap does not prolong old geometry."""
        pipeline, _ = self.pipeline()
        messages = [
            self.message(ORIGIN, (ego_update(ORIGIN), object_update(ORIGIN))),
            self.message(ORIGIN + 2_000_000_000, (ego_update(ORIGIN + 2_000_000_000),)),
        ]
        with self.readers(messages):
            sample = pipeline.sample_at(
                self.source, timestamp_ns=ORIGIN + 1_000_000_000
            )
        self.assertIsNone(sample.data.scene["ego"]["speed_mps"])
        self.assertEqual(sample.data.scene["objects"], [])
        self.assertIsNone(sample.data.scene["ego_waiting"]["time_waiting_in_seconds"])

    def test_explicit_time_ignores_original_timeframe(self):
        """Replay uses neutral bounds without mutating the caller's configuration."""
        config = replace(
            self.config, timeframe=TimeFrame(ORIGIN + 1, ORIGIN + 200_000_000)
        )
        pipeline, _ = self.pipeline(config)
        with self.readers(list(recording(2))) as readers:
            sample = pipeline.sample_at(
                self.source, timestamp_ns=ORIGIN + 1_000_000_000
            )
        self.assertIs(pipeline.config, config)
        self.assertEqual(readers[0].timeframe, TimeFrame())
        self.assertEqual(
            sample.manifest["config"]["timeframe"], {"start_ns": None, "end_ns": None}
        )

    def test_selected_stream_bounds_are_inclusive_and_not_recording_wide(self):
        """Unselected topics do not extend the admissible replay interval."""
        selected = list(recording(0.2))
        messages = [
            BagMessage("/ignored", "other", ORIGIN - 1, 0, None),
            *selected,
            BagMessage("/ignored", "other", ORIGIN + 200_000_001, 0, None),
        ]
        for target in (ORIGIN, ORIGIN + 200_000_000):
            with self.subTest(inside=target):
                pipeline, _ = self.pipeline()
                with self.readers(messages):
                    self.assertIsNotNone(
                        pipeline.sample_at(self.source, timestamp_ns=target)
                    )
        for target in (ORIGIN - 1, ORIGIN + 200_000_001):
            with self.subTest(outside=target):
                pipeline, _ = self.pipeline()
                with self.readers(messages) as readers:
                    with self.assertRaises(ValueError):
                        pipeline.sample_at(self.source, timestamp_ns=target)
                self.assertTrue(readers[0].closed)
                self.assertNotIn("/ignored", readers[0].selected)

    def test_invalid_timestamp_types_and_negative_values_raise(self):
        """Nanoseconds are explicit nonnegative Python integers, excluding bool."""
        pipeline, _ = self.pipeline()
        for value in (True, False, 1.0, "10000000000", None, -1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                pipeline.sample_at(self.source, timestamp_ns=value)

    def test_no_selected_messages_has_no_replay_interval(self):
        """An empty selected stream cannot provide any valid decision instant."""
        pipeline, _ = self.pipeline()
        with self.readers(
            [BagMessage("/ignored", "other", ORIGIN, 0, None)]
        ) as readers:
            with self.assertRaises(ValueError):
                pipeline.sample_at(self.source, timestamp_ns=ORIGIN)
        self.assertTrue(readers[0].closed)

    def test_alias_resolution_uses_selected_topics_and_closes_reader(self):
        """The real alias resolver and public entry point share source semantics."""
        scenes = self.root / "scenes.yml"
        scenes.write_text("scenes:\n  - alias: follow-up\n    paths: fixture.mcap\n")
        pipeline, _ = self.pipeline()
        with self.readers(list(recording(0.1))) as readers:
            sample = pipeline.sample_at(
                "follow-up", timestamp_ns=ORIGIN, config_path=scenes
            )
        resolved = tuple(path.resolve() for path in self.source.paths)
        self.assertEqual(readers[0].source, SceneSource("follow-up", resolved))
        self.assertEqual(readers[0].selected, ("/synthetic",))
        self.assertEqual(sample.manifest["scene_id"], "follow-up")
        self.assertTrue(readers[0].closed)

    def test_extraction_error_keeps_context_and_closes_reader(self):
        """Broken extraction remains an explicit error rather than an empty scene."""
        pipeline, _ = self.pipeline()
        bad = self.message(
            ORIGIN, (ChannelUpdate("undeclared", ORIGIN, ORIGIN, "", {}),)
        )
        with self.readers([bad]) as readers:
            with self.assertRaisesRegex(
                ValueError, "Extraction failed.*synthetic"
            ) as error:
                pipeline.sample_at(self.source, timestamp_ns=ORIGIN)
        self.assertIsInstance(error.exception.__cause__, ValueError)
        self.assertTrue(readers[0].closed)

    def test_full_history_and_early_static_transform_survive_short_plot_window(self):
        """Warmup informs durations and localization while plots keep a short past."""
        config = replace(self.config, observation_duration_s=1.0)
        edge = {
            "parent": "map",
            "child": "sensor",
            "source_ns": ORIGIN,
            "received_ns": ORIGIN,
            "position": (5, 0, 0),
            "orientation": (0, 0, 0, 1),
        }
        static = ChannelUpdate(
            "transforms.static", ORIGIN, ORIGIN, "", (edge,), persistent=True
        )
        messages = [self.message(ORIGIN, (static,))]
        for message in recording(8):
            updates = tuple(
                (
                    replace(item, frame_id="sensor")
                    if item.channel == "objects.tracked"
                    else item
                )
                for item in message.data
            )
            messages.append(replace(message, data=updates))
        pipeline, _ = self.pipeline(config, plots=True)
        target = ORIGIN + 8_000_000_000
        with self.readers(messages):
            sample = pipeline.sample_at(self.source, timestamp_ns=target)
        self.assertEqual(
            sample.manifest["observation_start_ns"], str(target - 1_000_000_000)
        )
        obj = sample.data.scene["objects"][0]
        self.assertEqual(obj["distance_m"], 20.0)
        self.assertEqual(obj["stationary_for_s"], 8.0)
        self.assertEqual(
            sample.data.scene["ego_waiting"]["time_waiting_in_seconds"], 8.0
        )
        for figure in sample.plots.values():
            track = next(
                trace for trace in figure.data if trace.name == "Track track-0"
            )
            self.assertEqual(len(track.x), 11)
            self.assertEqual(list(track.x), [20.0] * 11)

    def test_repeated_calls_are_deterministic_and_writer_keeps_nonoverwrite_rule(self):
        """Identical timestamp calls reuse identity; another time changes identity."""
        pipeline, _ = self.pipeline()
        with self.readers(list(recording(2))):
            first = pipeline.sample_at(self.source, timestamp_ns=ORIGIN + 1_000_000_000)
            second = pipeline.sample_at(
                self.source, timestamp_ns=ORIGIN + 1_000_000_000
            )
            later = pipeline.sample_at(self.source, timestamp_ns=ORIGIN + 1_000_000_001)
        self.assertEqual(first.sample_id, second.sample_id)
        self.assertEqual(first.data.scene, second.data.scene)
        self.assertEqual(first.manifest, second.manifest)
        self.assertNotEqual(first.sample_id, later.sample_id)
        writer = SampleWriter(self.root / "out")
        writer.write(first)
        with self.assertRaises(FileExistsError):
            writer.write(second)

    def test_paused_public_trigger_iterator_is_unchanged_and_resumes(self):
        """An interleaved snapshot preserves all pipeline-owned streaming state."""
        config = replace(self.config, observation_duration_s=1.0, rearm_duration_s=0.2)
        messages = []
        for message in recording(6):
            elapsed = (message.received_ns - ORIGIN) / 1e9
            speed = 3 if 2 <= elapsed < 3 else 0
            updates = tuple(
                (
                    object_update(message.received_ns, speeds=[speed])
                    if item.channel == "objects.tracked"
                    else item
                )
                for item in message.data
            )
            messages.append(replace(message, data=updates))
        baseline, _ = self.pipeline(config)
        pipeline, _ = self.pipeline(config)
        with self.readers(messages) as readers:
            expected = list(baseline.iter_samples(self.source))
            iterator = pipeline.iter_samples(self.source)
            self.addCleanup(iterator.close)
            first = next(iterator)
            objects = {
                name: getattr(pipeline, name)
                for name in (
                    "store",
                    "history",
                    "windows",
                    "episodes",
                    "camera",
                    "events",
                    "run_metadata",
                )
            }
            before = (
                deepcopy(pipeline.events),
                deepcopy(pipeline.run_metadata),
                pipeline.message_count,
                pipeline._last_time,
                pipeline._next_tick,
            )
            follow_up = pipeline.sample_at(
                self.source, timestamp_ns=ORIGIN + 2_500_000_000
            )
            self.assertIsNotNone(follow_up)
            self.assertEqual(follow_up.data.scene["objects"][0]["speed_mps"], 3.0)
            for name, value in objects.items():
                self.assertIs(getattr(pipeline, name), value)
            after = (
                pipeline.events,
                pipeline.run_metadata,
                pipeline.message_count,
                pipeline._last_time,
                pipeline._next_tick,
            )
            self.assertEqual(before, after)
            actual = [first, *iterator]
        self.assertGreaterEqual(len(expected), 2)
        self.assertEqual(
            [sample.sample_id for sample in actual],
            [sample.sample_id for sample in expected],
        )
        self.assertEqual(
            [sample.data.scene for sample in actual],
            [sample.data.scene for sample in expected],
        )
        self.assertEqual(pipeline.events, baseline.events)
        self.assertEqual(pipeline.message_count, baseline.message_count)
        self.assertTrue(all(reader.closed for reader in readers))


if __name__ == "__main__":
    unittest.main()
