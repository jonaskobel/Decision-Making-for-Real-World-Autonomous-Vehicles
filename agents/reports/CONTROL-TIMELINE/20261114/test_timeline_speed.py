"""Targeted behavior checks for the notebook ego-speed strip."""

import unittest
from unittest.mock import patch
from dataclasses import replace
import numpy as np
import plotly.graph_objects as go

from test_notebook_timeline import Plotter, BASE, namespace
from scenes.types import SceneSource, BagMessage
from scenes.tests.fixtures import ego_update, SyntheticExtractor
from scenes.extraction.registry import ExtractorRegistry


class SpeedStripTests(unittest.TestCase):
    def ready(self):
        p = Plotter()
        p.loaded = True
        p.recording_start_ns = p.start_ns = BASE
        p.end_ns = BASE + 5_000_000_000
        p.operation_topic = None
        p.source = SceneSource("fixture", ())
        p.control_intervals = [(p.start_ns, p.end_ns, "Manual")]
        p.trigger_intervals = {
            "vehicles · A": [(p.start_ns, p.end_ns, "Trigger active")]
        }
        return p

    def test_planar_speed_freshness_and_nan(self):
        p = self.ready()
        original = ego_update(BASE)
        vector = np.array([3.0, 4.0, 90.0])
        item = replace(original, data=replace(original.data, velocity=vector))
        p._record_speed(item)
        self.assertEqual(p.speed_records, [(BASE, 5.0, BASE)])
        np.testing.assert_array_equal(item.data.velocity, vector)
        p._record_speed(ego_update(BASE + 1_000_000_000, speed=4, source_ns=BASE))
        p._record_speed(
            ego_update(BASE + 1_100_000_000, speed=4, source_ns=BASE + 1_200_000_000)
        )
        p._record_speed(ego_update(BASE + 1_200_000_000, speed=float("nan")))
        self.assertEqual(
            [value for _, value, _ in p.speed_records], [5.0, None, None, None]
        )
        p._record_speed(ego_update(BASE - 1, speed=99))
        self.assertEqual(len(p.speed_records), 4)

    def test_receipt_and_measurement_gaps_are_not_connected(self):
        p = self.ready()
        p.speed_records = [
            (BASE, 3.0, BASE),
            (BASE + 100_000_000, 4.0, BASE + 100_000_000),
            (BASE + 2_000_000_000, 5.0, BASE + 2_000_000_000),
        ]
        fig = p.plot([BASE + 123_456_789])
        speed = next(t for t in fig.data if t.name == "Ego speed")
        self.assertEqual(list(speed.y), [3.0, 4.0, None, 5.0])
        self.assertEqual(speed.xaxis, "x")
        self.assertEqual(speed.yaxis, "y2")
        self.assertFalse(speed.connectgaps)
        self.assertEqual(speed.x[-1], 2.0)
        self.assertEqual(speed.customdata[-1][0], str(BASE + 2_000_000_000))
        self.assertEqual(
            (
                fig.layout.shapes[0].yref,
                fig.layout.shapes[0].y0,
                fig.layout.shapes[0].y1,
            ),
            ("paper", 0, 1),
        )
        # Measurement-time gap without a receipt-time gap must also be broken.
        p.speed_records = [
            (BASE + 400_000_000, 3.0, BASE),
            (BASE + 800_000_000, 4.0, BASE + 800_000_000),
        ]
        fig = go.Figure()
        p._add_speed_trace(fig)
        self.assertEqual(list(fig.data[0].y), [3.0, None, 4.0])

    def test_pixel_height_domains_and_missing_data(self):
        p = self.ready()
        fig = p.plot([], row_height_px=25, speed_height_px=60)
        usable = fig.layout.height - fig.layout.margin.t - fig.layout.margin.b
        self.assertAlmostEqual(
            (fig.layout.yaxis2.domain[1] - fig.layout.yaxis2.domain[0]) * usable, 60
        )
        self.assertAlmostEqual(fig.layout.yaxis.domain[1] * usable, 2 * 25)
        self.assertEqual(fig.layout.yaxis2.type, "linear")
        self.assertEqual(
            len(
                [
                    a
                    for a in fig.layout.annotations
                    if a.name == "timeline-speed-missing"
                ]
            ),
            1,
        )
        before = fig.to_json()
        p._apply_layout(fig, list(fig.layout.yaxis.categoryarray))
        self.assertEqual(before, fig.to_json())
        for bad in [0, 76, 2.5, True]:
            with self.assertRaises(ValueError):
                p.plot([], speed_height_px=bad)

    def test_registry_forwarding_and_load_reset(self):
        p = self.ready()
        item = ego_update(BASE, speed=3)
        updates = (item,)
        message = BagMessage("/synthetic", "fixture", BASE, 0, updates)
        registry = ExtractorRegistry((SyntheticExtractor(),))
        wrapped = p._ObservedRegistry(registry, p._record_speed)
        self.assertIs(wrapped.extract(message)[0], item)
        self.assertEqual(p.speed_records[0][1], 3.0)

        class Reader:
            def __init__(self, source):
                pass

            def topics(self):
                return {"/synthetic": "fixture"}

            def iter_messages(self, topics, timeframe):
                yield message

        with (
            patch.dict(
                namespace, {"BagReader": Reader, "default_registry": lambda: registry}
            ),
            patch.object(Plotter, "_bounds", return_value=(BASE, BASE + 100_000_000)),
        ):
            p.load(SceneSource("synthetic", ()))
            self.assertEqual(p.speed_records, [(BASE, 3.0, BASE)])
            p.load(SceneSource("synthetic", ()))
            self.assertEqual(p.speed_records, [(BASE, 3.0, BASE)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
