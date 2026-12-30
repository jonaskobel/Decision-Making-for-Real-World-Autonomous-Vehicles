"""Behavior checks for the exact class cell, without executing unrelated notebook cells.
Run: PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python <this file>
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
import unittest

from mcap_ros2.writer import Writer
from scenes.config import PipelineConfig
from scenes.types import TriggerResult, TimeFrame

ROOT = Path(__file__).resolve().parents[4]
notebook = json.loads((ROOT / "dev/dev_demo2.ipynb").read_text())
namespace = {}
exec(
    "".join(
        next(c for c in notebook["cells"] if c.get("id") == "control-timeline-class")[
            "source"
        ]
    ),
    namespace,
)
Plotter = namespace["RosbagTimelinePlotter"]
BASE = 1757408435383044402


class ExpiringTrigger:
    name, requires = "expiry_test", ()

    def evaluate(self, context):
        active = context.state.timestamp_ns < BASE + 1_000_000_000
        return TriggerResult(
            self.name, "true" if active else "unknown", ("track-A",) if active else ()
        )


class TimelineTests(unittest.TestCase):
    def ready(self):
        obj = Plotter()
        obj.recording_start_ns = obj.start_ns = BASE
        obj.end_ns = BASE + 5_000_000_000
        obj.operation_topic = obj.OPERATIONS[0]
        return obj

    def test_modes_priority_partial_transition_and_expiry(self):
        p = self.ready()
        latest = {p.CONTROL: (BASE, (1,)), p.operation_topic: (BASE, (4, True, False))}
        self.assertEqual(p._control_label(latest, BASE), "Remote")
        latest[p.CONTROL] = (BASE, (4,))
        self.assertEqual(p._control_label(latest, BASE), "Manual")
        for code, label in [
            (2, "Partial autonomy · steering"),
            (3, "Partial autonomy · velocity"),
        ]:
            latest[p.CONTROL] = (BASE, (code,))
            self.assertEqual(p._control_label(latest, BASE), label)
        latest[p.CONTROL] = (BASE, (1,))
        latest[p.operation_topic] = (BASE, (4, True, True))
        self.assertEqual(p._control_label(latest, BASE), "Transition")
        self.assertEqual(p._control_label(latest, BASE + 500_000_001), "Unknown")
        self.assertEqual(
            p._control_label({p.CONTROL: (BASE, (1,))}, BASE),
            "Autoware · unknown source",
        )

    def test_event_mode_persists_but_periodic_mode_expires(self):
        p = self.ready()
        now = BASE + 4_000_000_000
        for topic in p.OPERATIONS:
            p.operation_topic = topic
            latest = {p.CONTROL: (now, (1,)), topic: (BASE, (4, True, False))}
            expected = (
                "Autoware · unknown source" if topic == p.OPERATIONS[0] else "Remote"
            )
            self.assertEqual(p._control_label(latest, now), expected)

    def test_anchor_switch_and_unknown_are_distinct(self):
        p = self.ready()
        p.trigger_changes = {
            "vehicles": [
                (BASE, "true", ("A",)),
                (BASE + 1_000_000_000, "true", ("B",)),
                (BASE + 2_000_000_000, "unknown", ()),
            ]
        }
        rows = p._trigger_intervals()
        self.assertEqual(
            rows["vehicles · A"][0], (BASE, BASE + 1_000_000_000, "Trigger active")
        )
        self.assertEqual(rows["vehicles · A"][1][2], "Trigger inactive")
        self.assertEqual(rows["vehicles · B"][1][2], "Trigger active")
        self.assertEqual(rows["vehicles · A"][-1][2], "Trigger unknown")
        self.assertEqual(rows["vehicles · B"][-1][2], "Trigger unknown")

    def test_sample_ns_precision_lines_and_validation(self):
        p = self.ready()
        p.source = namespace["SceneSource"]("fixture", ())
        p.loaded = True
        p.control_intervals = [(BASE, p.end_ns, "Manual")]
        p.trigger_intervals = {}
        stamp = BASE + 123_456_789
        figure = p.plot([stamp, stamp])
        self.assertEqual(len(figure.layout.shapes), 1)
        self.assertEqual(figure.layout.shapes[0].line.color, "red")
        self.assertEqual(figure.layout.shapes[0].x0, 0.123456789)
        self.assertEqual(figure.data[-1].customdata[0][0], str(stamp))
        for invalid in [True, float(stamp), str(stamp)]:
            with self.assertRaises(TypeError):
                p.plot([invalid])
        for invalid in [BASE - 1, p.end_ns + 1, 123]:
            with self.assertRaises(ValueError):
                p.plot([invalid])
        self.assertEqual(len(p.plot([]).layout.shapes or ()), 0)

    def test_real_mcap_merge_tail_tick_timeframe_and_reload(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with Writer(str(folder / "a.mcap")) as writer:
                schema = writer.register_msgdef(
                    "test_msgs/msg/ControlMode", "uint8 mode\n"
                )
                writer.write_message(
                    Plotter.CONTROL, schema, {"mode": 1}, log_time=BASE
                )
                writer.write_message(
                    Plotter.CONTROL, schema, {"mode": 4}, log_time=BASE + 100_000_000
                )
            with Writer(str(folder / "b.mcap")) as writer:
                mode = writer.register_msgdef(
                    "test_msgs/msg/ControlMode", "uint8 mode\n"
                )
                clock = writer.register_msgdef("std_msgs/msg/Int32", "int32 data\n")
                writer.write_message(
                    Plotter.CONTROL, mode, {"mode": 4}, log_time=BASE + 200_000_000
                )
                writer.write_message(
                    "/unselected_sensor",
                    clock,
                    {"data": 0},
                    log_time=BASE + 2_000_000_000,
                )
            p = Plotter(trigger_groups=(ExpiringTrigger(),)).load(
                [folder / "b.mcap", folder / "a.mcap"]
            )
            self.assertEqual((p.start_ns, p.end_ns), (BASE, BASE + 2_000_000_000))
            self.assertEqual(
                next(a for a, _, state in p.control_intervals if state == "Manual"),
                BASE + 100_000_000,
            )
            self.assertEqual(p.control_intervals[-1][2], "Unknown")
            self.assertEqual(
                p.trigger_intervals["expiry_test · track-A"][-1][2], "Trigger unknown"
            )
            self.assertEqual(
                p.trigger_intervals["expiry_test · track-A"][0][1], BASE + 1_000_000_000
            )
            self.assertEqual(
                p.trigger_intervals["expiry_test · track-A"][-1][1], p.end_ns
            )
            # Reload must clear old anchors and mode evidence; bounded window still warms state.
            p.config = replace(
                p.config,
                timeframe=TimeFrame(BASE + 1_100_000_000, BASE + 1_900_000_000),
            )
            p.load(folder)
            self.assertEqual(list(p.trigger_intervals), ["expiry_test"])
            self.assertEqual(p.control_intervals, [(p.start_ns, p.end_ns, "Unknown")])
            self.assertEqual(
                p.trigger_intervals["expiry_test"],
                [(p.start_ns, p.end_ns, "Trigger unknown")],
            )

    def test_notebook_existing_cells_preserved(self):
        snapshot = Path("/private/tmp/dev_demo2_before_control_timeline.ipynb")
        if not snapshot.exists():
            self.skipTest("Original snapshot only available in implementation session")
        before = json.loads(snapshot.read_text())
        original = [
            c
            for c in notebook["cells"]
            if not c.get("id", "").startswith("control-timeline-")
        ]
        self.assertEqual(original, before["cells"])
        self.assertEqual(
            {k: v for k, v in notebook.items() if k != "cells"},
            {k: v for k, v in before.items() if k != "cells"},
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
