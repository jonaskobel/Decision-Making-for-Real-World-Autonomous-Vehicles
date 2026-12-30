"""Check spatial display contracts and selection consistency across plot modes."""

from collections import Counter
from dataclasses import replace
import unittest

import numpy as np
import plotly.graph_objects as go

from scenes.analysis.ego_path import EgoPathAnalyzer
from scenes.config import PipelineConfig
from scenes.output.plot_geometry import corridor_polygons, nearby_polygon
from scenes.output.plots import (
    ScenePlotter,
    ANCHOR_COLOR,
    PREDICTION_COLOR,
    configure_legend,
)
from scenes.state.history import TrackHistory
from scenes.state.store import StateStore
from scenes.tests.fixtures import ego_update, object_update
from scenes.types import ChannelUpdate, SceneWindow, EpisodeEvent, TriggerResult


def plot_fixture():
    """Build an anchor, a spatial prediction candidate and an excluded object.

    Args: None.
    Returns: Config, confirmed window and real analysis with untimed ego fallback.
    """
    config = PipelineConfig()
    time = 10_000_000_000
    objects = object_update(
        time,
        positions=((15.0, 0.0, 0.0), (-20.0, 3.0, 0.0), (-80.0, 20.0, 0.0)),
        identities=("anchor", "prediction", "excluded"),
    )
    batch = replace(
        objects.data,
        path_owner=np.array([0, 1]),
        path_offsets=np.array([0, 2, 4]),
        path_step_ns=np.array([1_000_000_000, 1_000_000_000]),
        path_confidence=np.array([1.0, 1.0]),
        path_position=np.array(
            [[15.0, 0.0, 0.0], [15.0, 0.0, 0.0], [-20.0, 3.0, 0.0], [5.0, 3.0, 0.0]]
        ),
        path_orientation=np.tile([0.0, 0.0, 0.0, 1.0], (4, 1)),
    )
    updates = (ego_update(time), replace(objects, data=batch))
    store, history = StateStore(), TrackHistory(60, 0.5)
    for update in updates:
        store.update(update)
        history.update(update)
    event = EpisodeEvent(
        "confirmed",
        "test:anchor",
        time,
        time,
        TriggerResult("test", "true", ("anchor",)),
    )
    window = SceneWindow(time, time, updates, store.snapshot(time), event)
    return config, window, EgoPathAnalyzer(config).analyze(window, history)


class PlotTests(unittest.TestCase):
    """Plot behavior tests. Args: Standard unittest.TestCase arguments."""

    def test_regions_match_configured_metres_and_skip_empty_segments(self):
        """Check metre-scale bounds and end extensions. Returns: None."""
        circle = nearby_polygon(5.0)
        np.testing.assert_allclose(np.linalg.norm(circle, axis=1), 5.0)
        np.testing.assert_allclose(circle[0], circle[-1], atol=1e-12)
        path = np.array([[0.0, 0.0], [0.0, 0.0], [0.0, 10.0], [np.nan, 10.0]])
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
                predictions = [t for t in figure.data if t.name == "Object prediction"]
                self.assertEqual(
                    [t.line.color for t in predictions],
                    [ANCHOR_COLOR, PREDICTION_COLOR],
                )
                traces = {t.name: t for t in figure.data}
                self.assertEqual(traces["Track anchor"].line.color, ANCHOR_COLOR)
                self.assertEqual(traces["Track predicti"].line.color, PREDICTION_COLOR)
                self.assertEqual(figure.layout.annotations[0].arrowcolor, ANCHOR_COLOR)
                self.assertEqual(
                    figure.layout.annotations[1].arrowcolor, PREDICTION_COLOR
                )
                self.assertTrue(all(t.fill == "toself" for t in figure.data[:3]))
                self.assertIn("assumed", figure.data[2].name)
                self.assertEqual(figure.data[2].line.width, 0)
                self.assertIn("Trigger object", traces)
                self.assertIn("Prediction near ego corridor", traces)
        np.testing.assert_array_equal(analysis.relevant, before)

    def test_repeated_geometry_and_predictions_have_one_grouped_legend_entry(self):
        """Keep every marker/path while listing each repeated category only once."""
        config, window, analysis = plot_fixture()
        timestamp = window.end_ns
        marker_updates = []
        expected_points = {}
        for channel, label, offset in (
            ("lanes.markers", "Lane geometry", 0.0),
            ("traffic.intersection_markers", "Intersection: planner geometry", 10.0),
        ):
            points = [
                np.array([[offset + i, 2.0, 0.0], [offset + i + 1.0, 3.0, 0.0]])
                for i in range(3)
            ]
            markers = tuple(
                {
                    "type": 4,
                    "points": value,
                    "source_ns": timestamp,
                    "frame_id": "map",
                    "position": (0.0, 0.0, 0.0),
                    "orientation": (0.0, 0.0, 0.0, 1.0),
                }
                for value in points
            )
            marker_updates.append(
                ChannelUpdate(channel, timestamp, timestamp, "map", markers)
            )
            expected_points[label] = points
        channels = dict(window.final_state.channels)
        channels.update({item.channel: item for item in marker_updates})
        state = replace(window.final_state, channels=channels)
        window = replace(
            window, final_state=state, updates=window.updates + tuple(marker_updates)
        )
        analysis = replace(analysis, context=replace(analysis.context, state=state))
        positions_before = analysis.context.geometry.position.copy()
        relevant_before = analysis.relevant.copy()
        reasons_before = analysis.reasons
        for mode in ("all", "relevant"):
            with self.subTest(mode=mode):
                figure = ScenePlotter(config).plot(window, analysis, mode, {})
                visible = Counter(
                    trace.name for trace in figure.data if trace.showlegend is not False
                )
                for label in (*expected_points, "Object prediction"):
                    self.assertEqual(visible[label], 1)
                    traces = [trace for trace in figure.data if trace.name == label]
                    self.assertEqual(
                        len(traces), 2 if label == "Object prediction" else 3
                    )
                    self.assertTrue(traces[0].legendgroup)
                    self.assertEqual(len({trace.legendgroup for trace in traces}), 1)
                    if label in expected_points:
                        for trace, points in zip(traces, expected_points[label]):
                            np.testing.assert_allclose(trace.x, points[:, 0])
                            np.testing.assert_allclose(trace.y, points[:, 1])
        np.testing.assert_array_equal(
            analysis.context.geometry.position, positions_before
        )
        np.testing.assert_array_equal(analysis.relevant, relevant_before)
        self.assertEqual(analysis.reasons, reasons_before)

    def test_history_stays_drawn_without_track_legend_and_objects_keep_local_ids(self):
        """Suppress historical track labels, retaining each selected current object ID."""
        config, window, analysis = plot_fixture()
        id_map = {"anchor": "O1", "prediction": "O2", "excluded": "O3"}
        for mode, expected in (("all", {"O1", "O2", "O3"}), ("relevant", {"O1", "O2"})):
            with self.subTest(mode=mode):
                figure = ScenePlotter(config).plot(window, analysis, mode, id_map)
                histories = [
                    trace
                    for trace in figure.data
                    if trace.name and trace.name.startswith("Track ")
                ]
                self.assertEqual(len(histories), len(expected))
                self.assertTrue(all(trace.showlegend is False for trace in histories))
                self.assertTrue(all(len(trace.x) > 0 for trace in histories))
                visible = [
                    trace.name for trace in figure.data if trace.showlegend is not False
                ]
                self.assertEqual(
                    {name for name in visible if name in id_map.values()}, expected
                )
                self.assertTrue(all(visible.count(name) == 1 for name in expected))
                self.assertEqual(visible.count("Ego: traveled path"), 1)
                self.assertEqual(visible.count("Ego"), 1)
                self.assertEqual(visible.count("Trigger object"), 1)
                self.assertEqual(visible.count("Prediction near ego corridor"), 1)
                self.assertNotIn("Reference heading (assumed)", visible)
                self.assertIn(
                    "assumed",
                    next(
                        trace.name
                        for trace in figure.data
                        if trace.name.startswith("Ego corridor")
                    ),
                )
        figure = ScenePlotter(config).plot(
            window, analysis, "all", {"anchor": "O1", "prediction": "O2"}
        )
        raw_object = [trace for trace in figure.data if trace.name == "excluded"]
        self.assertEqual(len(raw_object), 1)
        self.assertGreater(len(raw_object[0].x), 1)
        self.assertIs(raw_object[0].showlegend, False)
        visible = [trace.name for trace in figure.data if trace.showlegend is not False]
        self.assertNotIn("excluded", visible)
        self.assertEqual(visible.count("O1"), 1)
        self.assertEqual(visible.count("O2"), 1)
        self.assertTrue(
            any(
                trace.mode == "markers+text" and list(trace.text) == ["excluded"]
                for trace in figure.data
            )
        )

    def test_cached_hidden_traffic_labels_recover_one_entry_without_changing_geometry(
        self,
    ):
        """Recover legacy/current traffic legends while translating planner wording."""
        for names in (
            ("Ampel: Planer-Bezugspunkt",),
            ("Ampel",),
            ("Traffic light: planner reference point",),
            ("Traffic light",),
            ("Ampel: Planer-Bezugspunkt", "Traffic light"),
        ):
            with self.subTest(names=names):
                figure = go.Figure()
                for index, name in enumerate(names):
                    figure.add_trace(
                        go.Scatter(
                            x=[10.0 + index],
                            y=[2.0],
                            mode="markers+text",
                            name=name,
                            text=["Ampel: Planer-Bezugspunkt"],
                            showlegend=False,
                        )
                    )
                figure.add_trace(
                    go.Scatter(
                        x=[15.0],
                        y=[1.0],
                        mode="markers+text",
                        text=["O1"],
                        showlegend=False,
                    )
                )
                geometry_before = [
                    (tuple(trace.x), tuple(trace.y)) for trace in figure.data
                ]
                configure_legend(figure)
                traffic = list(figure.data[:-1])
                self.assertEqual(
                    [trace.name for trace in traffic], ["Traffic light"] * len(names)
                )
                self.assertEqual(
                    sum(trace.showlegend is not False for trace in traffic), 1
                )
                self.assertEqual(
                    {trace.legendgroup for trace in traffic}, {"Traffic light"}
                )
                self.assertTrue(
                    all(
                        list(trace.text) == ["Traffic light: planner reference point"]
                        for trace in traffic
                    )
                )
                self.assertIs(figure.data[-1].showlegend, False)
                self.assertEqual(list(figure.data[-1].text), ["O1"])
                self.assertEqual(
                    [(tuple(trace.x), tuple(trace.y)) for trace in figure.data],
                    geometry_before,
                )
                first = figure.to_json()
                configure_legend(figure)
                self.assertEqual(figure.to_json(), first)

    def test_cached_mixed_language_figure_translates_without_changing_geometry_or_style(
        self,
    ):
        """Translate cached display text and deduplicate mixed-language categories."""
        figure = go.Figure(
            [
                go.Scatter(
                    x=[1.0, 2.0],
                    y=[3.0, 4.0],
                    name="Fahrspurgeometrie",
                    mode="lines",
                    line={"color": "#123456", "width": 3, "dash": "dot"},
                ),
                go.Scatter(
                    x=[5.0, 6.0],
                    y=[7.0, 8.0],
                    name="Lane geometry",
                    mode="lines",
                    line={"color": "#654321", "width": 1},
                ),
                go.Scatter(
                    x=[9.0],
                    y=[10.0],
                    name="Ampel: Planer-Bezugspunkt",
                    mode="markers+text",
                    text=["Ampel: Planer-Bezugspunkt"],
                    hovertext=["Geometrie unsicher"],
                    hovertemplate="Prognose nahe Ego-Korridor<extra></extra>",
                    marker={"symbol": "diamond", "color": "#f59e0b", "size": 12},
                ),
            ]
        )
        figure.update_layout(
            title="Gesamtszene · 5.00 s Beobachtung",
            xaxis_title="Vorwärts [m] · Ego am Entscheidungszeitpunkt",
            yaxis_title="Links [m]",
        )
        figure.add_annotation(
            x=0,
            y=1,
            xref="paper",
            yref="paper",
            showarrow=False,
            text="2 Objekte: Geometrie unvollständig",
        )
        geometry_before = [
            (
                tuple(trace.x),
                tuple(trace.y),
                trace.mode,
                trace.line.to_plotly_json(),
                trace.marker.to_plotly_json(),
            )
            for trace in figure.data
        ]
        annotation_position = (
            figure.layout.annotations[0].x,
            figure.layout.annotations[0].y,
        )
        configure_legend(figure)
        self.assertEqual(
            [trace.name for trace in figure.data],
            ["Lane geometry", "Lane geometry", "Traffic light"],
        )
        self.assertEqual(
            sum(
                trace.name == "Lane geometry" and trace.showlegend is not False
                for trace in figure.data
            ),
            1,
        )
        self.assertEqual(
            list(figure.data[2].text), ["Traffic light: planner reference point"]
        )
        self.assertEqual(list(figure.data[2].hovertext), ["Uncertain geometry"])
        self.assertEqual(
            figure.data[2].hovertemplate, "Prediction near ego corridor<extra></extra>"
        )
        self.assertIn("observation", figure.layout.title.text.lower())
        self.assertNotIn("Gesamtszene", figure.layout.title.text)
        self.assertIn("Forward", figure.layout.xaxis.title.text)
        self.assertNotIn("Entscheidungszeitpunkt", figure.layout.xaxis.title.text)
        self.assertEqual(figure.layout.yaxis.title.text, "Left [m]")
        self.assertIn("objects", figure.layout.annotations[0].text)
        self.assertNotIn("unvollständig", figure.layout.annotations[0].text)
        self.assertEqual(
            (figure.layout.annotations[0].x, figure.layout.annotations[0].y),
            annotation_position,
        )
        self.assertEqual(
            [
                (
                    tuple(trace.x),
                    tuple(trace.y),
                    trace.mode,
                    trace.line.to_plotly_json(),
                    trace.marker.to_plotly_json(),
                )
                for trace in figure.data
            ],
            geometry_before,
        )
        first = figure.to_json()
        configure_legend(figure)
        self.assertEqual(figure.to_json(), first)

    def test_missing_geometry_still_draws_context_regions(self):
        """An unavailable corridor must not break either plot. Returns: None."""
        config, window, analysis = plot_fixture()
        context = replace(analysis.context, geometry=None)
        analysis = replace(analysis, context=context)
        for mode in ("all", "relevant"):
            figure = ScenePlotter(config).plot(window, analysis, mode, {})
            self.assertEqual(figure.data[0].name, "Influence zone")
            self.assertTrue(figure.data[1].name.startswith("Nearby area"))
            self.assertFalse(
                any(t.name.startswith("Ego corridor") for t in figure.data)
            )
