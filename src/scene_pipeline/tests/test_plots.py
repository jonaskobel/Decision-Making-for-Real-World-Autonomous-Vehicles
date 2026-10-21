"""Check spatial display contracts and selection consistency across plot modes."""

from dataclasses import replace
import unittest

import numpy as np

from scene_pipeline.analysis.ego_path import EgoPathAnalyzer
from scene_pipeline.config import PipelineConfig
from scene_pipeline.output.plot_geometry import corridor_polygons, nearby_polygon
from scene_pipeline.output.plots import ScenePlotter, ANCHOR_COLOR, PREDICTION_COLOR
from scene_pipeline.state.history import TrackHistory
from scene_pipeline.state.store import StateStore
from scene_pipeline.tests.fixtures import ego_update, object_update
from scene_pipeline.types import SceneWindow, EpisodeEvent, TriggerResult


def plot_fixture():
    """Build an anchor, a spatial prediction candidate and an excluded object.

    Args: None.
    Returns: Config, confirmed window and real analysis with untimed ego fallback.
    """
    config = PipelineConfig()
    time = 10_000_000_000
    objects = object_update(
        time, positions=((15., 0., 0.), (-20., 3., 0.), (-80., 20., 0.)),
        identities=("anchor", "prediction", "excluded"),
    )
    batch = replace(
        objects.data,
        path_owner=np.array([0, 1]), path_offsets=np.array([0, 2, 4]),
        path_step_ns=np.array([1_000_000_000, 1_000_000_000]),
        path_confidence=np.array([1., 1.]),
        path_position=np.array([[15., 0., 0.], [15., 0., 0.],
                                [-20., 3., 0.], [5., 3., 0.]]),
        path_orientation=np.tile([0., 0., 0., 1.], (4, 1)),
    )
    updates = (ego_update(time), replace(objects, data=batch))
    store, history = StateStore(), TrackHistory(60, .5)
    for update in updates:
        store.update(update)
        history.update(update)
    event = EpisodeEvent(
        "confirmed", "test:anchor", time, time,
        TriggerResult("test", "true", ("anchor",)),
    )
    window = SceneWindow(time, time, updates, store.snapshot(time), event)
    return config, window, EgoPathAnalyzer(config).analyze(window, history)


class PlotTests(unittest.TestCase):
    """Plot behavior tests. Args: Standard unittest.TestCase arguments."""

    def test_regions_match_configured_metres_and_skip_empty_segments(self):
        """Check metre-scale bounds and end extensions. Returns: None."""
        circle = nearby_polygon(5.)
        np.testing.assert_allclose(np.linalg.norm(circle, axis=1), 5.)
        np.testing.assert_allclose(circle[0], circle[-1], atol=1e-12)
        path = np.array([[0., 0.], [0., 0.], [0., 10.], [np.nan, 10.]])
        polygons = corridor_polygons(path, 1.5)
        vertices = polygons[np.isfinite(polygons).all(axis=1)]
        np.testing.assert_allclose(vertices.min(axis=0), [-1.5, -1.5])
        np.testing.assert_allclose(vertices.max(axis=0), [1.5, 11.5])
        self.assertEqual(corridor_polygons(np.zeros((2, 2)), 1.5).shape, (0, 2))

    def test_both_modes_share_colors_and_preserve_object_selection(self):
        """Check colors, layers and paths without changing selection. Returns: None."""
        config, window, analysis = plot_fixture()
        self.assertEqual(analysis.predicted_conflict, (None, None, None))
        self.assertIn("predicted_path_near_corridor", analysis.reasons[0])
        self.assertIn("predicted_path_near_corridor", analysis.reasons[1])
        before = analysis.relevant.copy()
        for mode, expected_count in (("all", 3), ("relevant", 2)):
            with self.subTest(mode=mode):
                figure = ScenePlotter(config).plot(window, analysis, mode, {})
                markers = [t for t in figure.data if t.mode == "markers+text"]
                self.assertEqual(len(markers), expected_count)
                self.assertEqual(markers[0].marker.color, ANCHOR_COLOR)
                self.assertEqual(markers[1].marker.color, PREDICTION_COLOR)
                predictions = [t for t in figure.data if t.name == "Objektprognose"]
                self.assertEqual([t.line.color for t in predictions],
                                 [ANCHOR_COLOR, PREDICTION_COLOR])
                traces = {t.name: t for t in figure.data}
                self.assertEqual(traces["Track anchor"].line.color, ANCHOR_COLOR)
                self.assertEqual(traces["Track predicti"].line.color, PREDICTION_COLOR)
                self.assertEqual(figure.layout.annotations[0].arrowcolor, ANCHOR_COLOR)
                self.assertEqual(figure.layout.annotations[1].arrowcolor, PREDICTION_COLOR)
                self.assertTrue(all(t.fill == "toself" for t in figure.data[:3]))
                self.assertIn("Annahme", figure.data[2].name)
                self.assertEqual(figure.data[2].line.width, 0)
                self.assertIn("Triggerobjekt", traces)
                self.assertIn("Prognose nahe Ego-Korridor", traces)
        np.testing.assert_array_equal(analysis.relevant, before)

    def test_missing_geometry_still_draws_context_regions(self):
        """An unavailable corridor must not break either plot. Returns: None."""
        config, window, analysis = plot_fixture()
        context = replace(analysis.context, geometry=None)
        analysis = replace(analysis, context=context)
        for mode in ("all", "relevant"):
            figure = ScenePlotter(config).plot(window, analysis, mode, {})
            self.assertEqual(figure.data[0].name, "Einflusszone")
            self.assertTrue(figure.data[1].name.startswith("Nähebereich"))
            self.assertFalse(any(t.name.startswith("Ego-Korridor") for t in figure.data))
