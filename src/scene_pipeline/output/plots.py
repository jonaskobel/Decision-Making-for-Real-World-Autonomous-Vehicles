"""Plots consume analysis results; they never re-evaluate trigger conditions."""

import numpy as np
import plotly.graph_objects as go

from ..analysis.geometry import box_polygon, transform_points, transform_matrix
from ..state.sampling import to_ego_matrix
from ..types import AnalysisResult, SceneWindow
from ..config import PipelineConfig


def add_line(figure, points, name, color, dash="solid", width=2, fill=None) -> None:
    """Append an XY trace.

    Args: figure is Plotly; points is XY; remaining arguments define appearance.
    Returns: None; figure is updated.
    """
    if not len(points):
        return
    points = np.asarray(points)
    figure.add_trace(
        go.Scatter(
            x=points[:, 0],
            y=points[:, 1],
            mode="lines",
            name=name,
            line=dict(color=color, dash=dash, width=width),
            fill=fill,
        )
    )


def draw_markers(figure, analysis, config) -> None:
    """Draw recorded lane/intersection geometry in ego coordinates.

    Args: figure is target; analysis supplies final state; config sets freshness.
    Returns: None; unsupported marker shapes are not invented.
    """
    state = analysis.context.state
    for channel, label, color in (
        ("lanes.markers", "Fahrspurgeometrie", "#999999"),
        ("traffic.intersection_markers", "Kreuzung: Planergeometrie", "#b7791f"),
    ):
        item = state.get(channel)
        if item is None:
            continue
        for marker in item.data:
            if marker["type"] not in (4, 5) or not len(marker["points"]):
                continue
            source_ns = marker["source_ns"] or item.received_ns
            matrix = to_ego_matrix(
                state, marker["frame_id"], source_ns, config.max_age_s
            )
            if matrix is None:
                continue
            try:
                pose = transform_matrix(marker["position"], marker["orientation"])
            except ValueError:
                continue
            points = transform_points(marker["points"], matrix @ pose)[:, :2]
            if marker["type"] == 5:
                points = separate_segments(points)
            add_line(figure, points, label, color, width=1)


def separate_segments(points: np.ndarray) -> np.ndarray:
    """Separate line-list pairs.

    Args: points is an XY list interpreted in pairs.
    Returns: XY array with NaN gaps to prevent spurious connections.
    """
    segments = [
        np.vstack((points[i : i + 2], [np.nan, np.nan]))
        for i in range(0, len(points) - 1, 2)
    ]
    return np.vstack(segments) if segments else np.empty((0, 2))


def draw_history(figure, window, analysis, selected_ids, config) -> None:
    """Draw only past measured tracks from the observation window.

    Args: figure/window/analysis provide plotting context; selected_ids filters
        objects or is None for all; config sets transform freshness.
    Returns: None.
    """
    state = analysis.context.state
    ego_points, tracks = [], {}
    for update in window.updates:
        if not window.start_ns <= update.received_ns <= window.end_ns:
            continue
        if update.channel not in ("ego.motion", "objects.tracked"):
            continue
        matrix = to_ego_matrix(
            state,
            update.frame_id,
            update.source_ns or update.received_ns,
            config.max_age_s,
        )
        if matrix is None:
            continue
        if update.channel == "ego.motion":
            ego_points.append(
                transform_points(update.data.position[None, :], matrix)[0, :2]
            )
            continue
        points = transform_points(update.data.position, matrix)
        for identity, point in zip(update.data.ids, points):
            if selected_ids is None or str(identity) in selected_ids:
                tracks.setdefault(str(identity), []).append(point[:2])
    add_line(figure, ego_points, "Ego: zurückgelegter Pfad", "#dc2626", width=3)
    for identity, points in tracks.items():
        add_line(figure, points, f"Track {identity[:8]}", "#74ad88", width=1)


def draw_objects(figure, analysis, selected_rows, id_map) -> None:
    """Draw current objects, orientation and available predictions.

    Args: figure is target; analysis provides aligned geometry; selected_rows are
        integer indices; id_map maps original tracks to sample-local names.
    Returns: None.
    """
    geometry = analysis.context.geometry
    for row in selected_rows:
        if not np.isfinite(geometry.position[row, :2]).all():
            continue
        identity = str(geometry.ids[row])
        name = id_map.get(identity, identity[:8])
        color = "#16a34a" if geometry.objects.labels[row] in (1, 2, 3, 4) else "#2563eb"
        if analysis.uncertain[row]:
            color = "#d97706"
        width = 3 if analysis.relevant[row] else 1
        if geometry.valid[row]:
            polygon = box_polygon(
                geometry.position[row], geometry.yaw[row], geometry.dimensions[row]
            )
            add_line(figure, polygon, name, color, width=width)
            end = geometry.position[row, :2] + 3 * np.array(
                [np.cos(geometry.yaw[row]), np.sin(geometry.yaw[row])]
            )
            figure.add_annotation(
                x=end[0],
                y=end[1],
                ax=geometry.position[row, 0],
                ay=geometry.position[row, 1],
                xref="x",
                yref="y",
                axref="x",
                ayref="y",
                showarrow=True,
                arrowcolor=color,
            )
        figure.add_trace(
            go.Scatter(
                x=[geometry.position[row, 0]],
                y=[geometry.position[row, 1]],
                mode="markers+text",
                text=[name],
                textposition="top center",
                marker=dict(color=color),
                showlegend=False,
                hovertext=", ".join(analysis.reasons[row]),
            )
        )


def draw_predictions(figure, analysis, rows, config) -> None:
    """Draw predictions known at the decision time only.

    Args: figure is target; analysis supplies current batches; rows filters owners;
        config bounds prediction horizon.
    Returns: None.
    """
    state, geometry = analysis.context.state, analysis.context.geometry
    item = state.get("objects.tracked", config.max_age_s)
    if item is None or geometry is None:
        return
    matrix = to_ego_matrix(state, item.frame_id, item.source_ns, config.max_age_s)
    if matrix is None:
        return
    selected = set(rows)
    batch = geometry.objects
    for index, owner in enumerate(batch.path_owner):
        if owner not in selected or batch.path_step_ns[index] <= 0:
            continue
        start, end = batch.path_offsets[index : index + 2]
        times = (
            item.source_ns
            + np.arange(end - start, dtype="int64") * batch.path_step_ns[index]
        )
        keep = (times >= state.timestamp_ns) & (
            times <= state.timestamp_ns + int(config.analysis.horizon_s * 1e9)
        )
        points = transform_points(batch.path_position[start:end], matrix)[keep, :2]
        add_line(figure, points, "Objektprognose", "#74ad88", dash="dot", width=1)


class ScenePlotter:
    """Scene visualization. Args: config defines ego footprint and transform age."""

    def __init__(self, config: PipelineConfig):
        """Store configuration. Args: config is PipelineConfig. Returns: None."""
        self.config = config

    def plot(
        self, window: SceneWindow, analysis: AnalysisResult, mode: str, id_map: dict
    ):
        """Create one scene figure.

        Args: window contains past data; analysis is the shared result; mode is
            all/relevant; id_map maps original tracks to sample-local labels.
        Returns: Plotly Figure in ego coordinates at confirmation time.
        """
        if mode not in ("all", "relevant"):
            raise ValueError("mode must be all or relevant")
        figure = go.Figure()
        add_line(
            figure, analysis.zone, "Einflusszone", "rgba(50,130,120,0.2)", fill="toself"
        )
        cfg = self.config.analysis
        if analysis.context.state.get("ego.motion", self.config.max_age_s) is not None:
            add_line(
                figure,
                box_polygon([0, 0], 0, [cfg.ego_length_m, cfg.ego_width_m]),
                "Ego",
                "#dc2626",
                width=3,
            )
            figure.add_annotation(
                x=5,
                y=0,
                ax=0,
                ay=0,
                xref="x",
                yref="y",
                axref="x",
                ayref="y",
                showarrow=True,
                arrowcolor="#dc2626",
                arrowwidth=3,
            )
        geometry = analysis.context.geometry
        selected_ids = None
        if geometry is not None:
            rows = (
                np.arange(len(geometry.ids))
                if mode == "all"
                else np.flatnonzero(analysis.relevant | analysis.uncertain)
            )
            selected_ids = (
                set(map(str, geometry.ids[rows])) if mode == "relevant" else None
            )
            draw_objects(figure, analysis, rows, id_map)
            draw_predictions(figure, analysis, rows, self.config)
            label = (
                "Geplante Trajektorie"
                if geometry.corridor_source == "planned_trajectory"
                else "Referenzrichtung (Annahme)"
            )
            add_line(figure, geometry.corridor, label, "#dc2626", dash="dash")
            if analysis.uncertain.any():
                figure.add_annotation(
                    x=0,
                    y=1,
                    xref="paper",
                    yref="paper",
                    showarrow=False,
                    text=f"{int(analysis.uncertain.sum())} Objekte: Geometrie unvollständig",
                )
        draw_history(figure, window, analysis, selected_ids, self.config)
        draw_markers(figure, analysis, self.config)
        self._draw_traffic(figure, analysis)
        figure.update_layout(
            title=f"{'Gesamtszene' if mode == 'all' else 'Relevante Szene'} · "
            f"{(window.end_ns-window.start_ns)/1e9:.2f} s Beobachtung",
            xaxis_title="Vorwärts [m] · Ego bei Bestätigung",
            yaxis_title="Links [m]",
            template="plotly_white",
            yaxis=dict(scaleanchor="x", scaleratio=1),
            legend=dict(orientation="h", y=-0.2),
        )
        return figure

    def _draw_traffic(self, figure, analysis) -> None:
        """Draw a planner reference without calling it an observed lamp position.

        Args: figure is target; analysis supplies the original factor pose.
        Returns: None.
        """
        reference = analysis.traffic["traffic_signal"]["planner_reference"]
        item = analysis.context.state.get(
            "traffic.planning_factors", self.config.max_age_s
        )
        if reference is None or item is None:
            return
        matrix = to_ego_matrix(
            analysis.context.state,
            item.frame_id,
            item.source_ns or item.received_ns,
            self.config.max_age_s,
        )
        if matrix is None:
            return
        point = transform_points(np.array([reference["position"]]), matrix)[0]
        figure.add_trace(
            go.Scatter(
                x=[point[0]],
                y=[point[1]],
                mode="markers+text",
                text=["Ampel: Planer-Bezugspunkt"],
                textposition="top center",
                marker=dict(symbol="diamond", size=12, color="#f59e0b"),
                name="Ampel: Planer-Bezugspunkt",
            )
        )
