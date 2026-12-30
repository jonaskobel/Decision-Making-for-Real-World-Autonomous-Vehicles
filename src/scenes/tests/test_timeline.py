"""Full-recording diagnostic timelines preserve sampling state and explicit markers."""

from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
import plotly.graph_objects as go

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
    recording,
)
from scenes.tests.test_io_state import write_recording
from scenes.tests.test_timestamp_sampling import ControlledReader
from scenes.timeline import RosbagTimelinePlotter
from scenes.types import BagMessage

ORIGIN = 10_000_000_000
END = ORIGIN + 8_000_000_000


class TimelineTests(unittest.TestCase):
    """Exercise the actual replay/rendering with controlled decoded messages."""

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        path = self.root / "fixture.mcap"
        write_recording(path, [(ORIGIN, 1), (END, 2)])
        self.source = SceneSource("fixture", (path,))
        self.config = PipelineConfig(
            require_camera=False,
            stopped=StoppedVehicleConfig(min_stationary_duration_s=0.0),
        )

    def registry(self):
        return ExtractorRegistry((SyntheticExtractor(),))

    @contextmanager
    def reader(self, messages):
        """Keep real indexed summary bounds, replacing only decoded record IO."""
        reader = ControlledReader(self.source, messages)
        with patch("scene_pipeline.timeline.BagReader", return_value=reader):
            yield reader

    def test_entire_recording_ignores_sampling_timeframe_without_building_samples(self):
        config = replace(
            self.config,
            timeframe=TimeFrame(ORIGIN + 2_000_000_000, ORIGIN + 4_000_000_000),
            require_camera=True,
        )
        messages = list(recording(7, config.camera_topic))
        with (
            self.reader(messages) as reader,
            patch(
                "scene_pipeline.pipeline.SampleBuilder.build",
                side_effect=AssertionError("diagnostic built a sample"),
            ) as builder,
            patch(
                "scene_pipeline.pipeline.EgoPathAnalyzer.analyze",
                side_effect=AssertionError("diagnostic ran sample analysis"),
            ) as analyzer,
        ):
            timeline = RosbagTimelinePlotter(config, registry=self.registry()).load(
                self.source
            )
        self.assertEqual((timeline.start_ns, timeline.end_ns), (ORIGIN, END))
        self.assertEqual(reader.read[0].received_ns, ORIGIN)
        self.assertEqual(reader.read[-1].received_ns, ORIGIN + 7_000_000_000)
        self.assertNotIn(config.camera_topic, reader.selected)
        self.assertTrue(reader.closed)
        builder.assert_not_called()
        analyzer.assert_not_called()
        self.assertEqual(config.timeframe.start_ns, ORIGIN + 2_000_000_000)
        intervals = timeline.trigger_intervals["stopped_vehicle · track-0"]
        self.assertEqual(intervals[0][0], ORIGIN)
        self.assertEqual(intervals[0][2], "Trigger active")
        self.assertEqual(intervals[-1][2], "Trigger unknown")
        self.assertEqual(intervals[-1][1], END)
        figure = timeline.plot()
        self.assertEqual(tuple(figure.layout.xaxis.range), (0.0, 8.0))
        self.assertEqual(list(figure.layout.meta["sample_timestamps_ns"]), [])
        self.assertEqual(len(figure.layout.shapes or ()), 0)
        explicit = [ORIGIN + 123_456_789, ORIGIN + 7_500_000_000]
        figure = timeline.plot(explicit)
        self.assertEqual(
            [shape.x0 for shape in figure.layout.shapes], [0.123456789, 7.5]
        )
        self.assertTrue(
            all(
                shape.yref == "paper" and shape.y0 == 0 and shape.y1 == 1
                for shape in figure.layout.shapes
            )
        )

    def test_mode_priority_gaps_event_state_and_reload(self):
        control = RosbagTimelinePlotter.CONTROL
        periodic = RosbagTimelinePlotter.OPERATIONS[0]

        def envelope(time_ns, topic, **values):
            return BagMessage(topic, "fixture", time_ns, 0, SimpleNamespace(**values))

        messages = [
            envelope(ORIGIN, control, mode=1),
            envelope(
                ORIGIN,
                periodic,
                mode=4,
                is_autoware_control_enabled=True,
                is_in_transition=False,
            ),
            envelope(ORIGIN + 200_000_000, control, mode=4),
            envelope(ORIGIN + 1_000_000_000, control, mode=1),
        ]
        timeline = RosbagTimelinePlotter(self.config, registry=self.registry())
        with self.reader(messages):
            timeline.load(self.source)
        self.assertEqual(timeline.control_intervals[0][2], "Remote")
        self.assertIn(
            (ORIGIN + 200_000_000, ORIGIN + 700_000_001, "Manual"),
            timeline.control_intervals,
        )
        self.assertTrue(
            any(
                start == ORIGIN + 1_000_000_000 and label == "Autoware · unknown source"
                for start, _, label in timeline.control_intervals
            )
        )
        self.assertEqual(timeline.control_intervals[-1][2], "Unknown")
        event_topic = "/system/operation_mode/state"
        messages = [
            envelope(ORIGIN, control, mode=1),
            envelope(
                ORIGIN,
                event_topic,
                mode=4,
                is_autoware_control_enabled=True,
                is_in_transition=False,
            ),
            envelope(ORIGIN + 2_000_000_000, control, mode=1),
        ]
        with self.reader(messages):
            timeline.load(self.source)
        self.assertEqual(timeline.operation_topic, event_topic)
        self.assertTrue(
            any(
                start == ORIGIN + 2_000_000_000 and label == "Remote"
                for start, _, label in timeline.control_intervals
            )
        )
        with self.reader([envelope(ORIGIN, control, mode=1)]):
            timeline.load(self.source)
        self.assertIsNone(timeline.operation_topic)
        self.assertEqual(timeline.control_intervals[0][2], "Autoware · unknown source")
        self.assertFalse(
            any(label == "Remote" for _, _, label in timeline.control_intervals)
        )
        self.assertEqual(timeline.speed_records, [])

    def test_speed_uses_planar_metres_per_second_and_breaks_gaps(self):
        first = ego_update(ORIGIN)
        first = replace(
            first, data=replace(first.data, velocity=np.array([3.0, 4.0, 90.0]))
        )
        messages = [
            BagMessage("/synthetic", "fixture", ORIGIN, 0, (first,)),
            BagMessage(
                "/synthetic",
                "fixture",
                ORIGIN + 100_000_000,
                1,
                (ego_update(ORIGIN + 100_000_000, 4.0),),
            ),
            BagMessage(
                "/synthetic",
                "fixture",
                ORIGIN + 2_000_000_000,
                2,
                (ego_update(ORIGIN + 2_000_000_000, 6.0),),
            ),
        ]
        with self.reader(messages):
            timeline = RosbagTimelinePlotter(
                self.config, registry=self.registry()
            ).load(self.source)
        figure = timeline.plot([ORIGIN + 1], speed_height_px=60)
        speed = next(trace for trace in figure.data if trace.name == "Ego speed")
        self.assertEqual(list(speed.y), [5.0, 4.0, None, 6.0])
        self.assertFalse(speed.connectgaps)
        self.assertEqual(speed.xaxis, "x")
        self.assertEqual(speed.yaxis, "y2")
        self.assertEqual(speed.x[-1], 2.0)
        self.assertEqual(speed.customdata[0][0], str(ORIGIN))
        usable = figure.layout.height - figure.layout.margin.t - figure.layout.margin.b
        self.assertAlmostEqual(
            (figure.layout.yaxis2.domain[1] - figure.layout.yaxis2.domain[0]) * usable,
            60.0,
        )
        self.assertEqual(figure.layout.shapes[0].x0, 1e-9)
        for invalid in [76, 0, True, 1.5]:
            with self.assertRaises(ValueError):
                timeline.plot(speed_height_px=invalid)
        for invalid in [True, float(ORIGIN), str(ORIGIN)]:
            with self.assertRaises(TypeError):
                timeline.plot([invalid])
        for invalid in [ORIGIN - 1, END + 1]:
            with self.assertRaises(ValueError):
                timeline.plot([invalid])

    def test_pipeline_convenience_preserves_paused_sampling_and_sample_facts(self):
        pipeline = ScenePipeline(self.config, self.registry(), plots=False)
        samples = pipeline.iter_from_messages(self.source, iter(recording(7)))
        self.addCleanup(samples.close)
        sample = next(samples)
        facts = deepcopy(sample.data.to_dict())
        history = deepcopy(pipeline.history.records)
        events = deepcopy(pipeline.events)
        cursor = (pipeline.message_count, pipeline._last_time, pipeline._next_tick)
        services = (
            pipeline.store,
            pipeline.history,
            pipeline.windows,
            pipeline.episodes,
            pipeline.camera,
        )
        with (
            self.reader(list(recording(7))),
            patch.object(
                pipeline.builder.__class__,
                "build",
                side_effect=AssertionError("timeline built a sample"),
            ),
        ):
            figure = pipeline.plot_timeline(
                self.source, [int(sample.data.scene["decision_time_ns"])]
            )
        self.assertEqual(sample.data.to_dict(), facts)
        self.assertEqual(pipeline.history.records, history)
        self.assertEqual(pipeline.events, events)
        self.assertEqual(
            (pipeline.message_count, pipeline._last_time, pipeline._next_tick), cursor
        )
        self.assertEqual(
            (
                pipeline.store,
                pipeline.history,
                pipeline.windows,
                pipeline.episodes,
                pipeline.camera,
            ),
            services,
        )
        self.assertEqual(
            figure.layout.meta["sample_timestamps_ns"],
            [sample.data.scene["decision_time_ns"]],
        )
        self.assertEqual(list(samples), [])

    def test_writer_creates_run_level_html_without_overwriting(self):
        writer = SampleWriter(self.root / "out")
        target = writer.write_timeline(go.Figure(go.Scatter(x=[0, 1], y=[0, 1])))
        self.assertEqual(target, self.root / "out/scene_timeline.html")
        original = target.read_bytes()
        self.assertIn(b"plotly", original)
        self.assertFalse((target.parent / "manifest.json").exists())
        with self.assertRaises(FileExistsError):
            writer.write_timeline(go.Figure())
        self.assertEqual(target.read_bytes(), original)
        for filename in ["../bad.html", str(self.root / "bad.html")]:
            with self.assertRaises(ValueError):
                writer.write_timeline(go.Figure(), filename)

    def test_cli_writes_actual_sample_markers_once_and_honors_output_flags(self):
        from scenes import __main__ as cli

        for flags, count, overview in [
            ([], 2, True),
            ([], 0, True),
            (["--max-samples", "1"], 1, True),
            (["--no-plots"], 2, False),
            (["--scan-only"], 2, False),
        ]:
            with self.subTest(flags=flags):
                samples = [
                    SimpleNamespace(
                        sample_id=f"s{i}",
                        data=SimpleNamespace(
                            scene={"decision_time_ns": str(ORIGIN + i)}
                        ),
                    )
                    for i in (() if count == 0 else (1, 2))
                ]
                closed = []

                def stream():
                    try:
                        yield from samples
                    finally:
                        closed.append(True)

                pipeline = Mock(events=[], message_count=42, run_metadata={})
                pipeline.iter_samples.return_value = stream()
                figure = go.Figure()
                pipeline.plot_timeline.return_value = figure
                writer = Mock()
                with (
                    patch.object(cli, "ScenePipeline", return_value=pipeline),
                    patch.object(cli, "SampleWriter", return_value=writer),
                    redirect_stdout(StringIO()),
                ):
                    self.assertEqual(
                        cli.main(
                            [
                                "--scene",
                                "fixture",
                                "--output",
                                str(self.root / "cli"),
                                *flags,
                            ]
                        ),
                        0,
                    )
                self.assertEqual(closed, [True])
                self.assertEqual(
                    writer.write.call_count, 0 if "--scan-only" in flags else count
                )
                if overview:
                    pipeline.plot_timeline.assert_called_once_with(
                        "fixture",
                        [ORIGIN + i for i in range(1, count + 1)],
                        config_path="scenes/scenes.yml",
                    )
                    writer.write_timeline.assert_called_once_with(figure)
                else:
                    pipeline.plot_timeline.assert_not_called()
                    writer.write_timeline.assert_not_called()
                if "--scan-only" in flags:
                    writer.write_events.assert_not_called()


if __name__ == "__main__":
    unittest.main()
