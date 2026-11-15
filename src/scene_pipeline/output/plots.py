"""Plots consume analysis results; they never re-evaluate trigger conditions."""

import numpy as np
import plotly.graph_objects as go

from ..analysis.geometry import box_polygon, transform_points, transform_matrix
from ..state.sampling import to_ego_matrix
from ..types import AnalysisResult, SceneWindow
from ..config import PipelineConfig
from .plot_geometry import nearby_polygon, corridor_polygons

EGO_COLOR = "#dc2626"
ANCHOR_COLOR = "#9333ea"
PREDICTION_COLOR = "#23766d"
UNCERTAIN_COLOR = "#d97706"
VEHICLE_COLOR = "#16a34a"
OTHER_COLOR = "#2563eb"
HISTORY_COLOR = "#74ad88"


_LEGACY_PLOT_LABELS = (
    ('Vorwärts [m] · Ego am Entscheidungszeitpunkt', 'Forward [m] · Ego at decision time'),
    ('Objekte: Geometrie unvollständig', 'objects: incomplete geometry'),
    ('Prognose nahe Ego-Korridor', 'Prediction near ego corridor'),
    ('Referenzrichtung (Annahme)', 'Reference heading (assumed)'),
    ('Kreuzung: Planergeometrie', 'Intersection: planner geometry'),
    ('Ampel: Planer-Bezugspunkt', 'Traffic light: planner reference point'),
    ('Referenzrichtung: Annahme', 'assumed reference heading'),
    ('Ego: zurückgelegter Pfad', 'Ego: traveled path'),
    ('Geplante Trajektorie', 'Planned trajectory'),
    ('Geometrie unsicher', 'Uncertain geometry'),
    ('Fahrspurgeometrie', 'Lane geometry'),
    ('Relevante Szene', 'Relevant scene'),
    ('Objektprognose', 'Object prediction'),
    ('Triggerobjekt', 'Trigger object'),
    ('Einflusszone', 'Influence zone'),
    ('Ego-Korridor', 'Ego corridor'),
    ('Nähebereich', 'Nearby area'),
    ('Gesamtszene', 'Full scene'),
    ('Beobachtung', 'observation'),
    ('Links [m]', 'Left [m]'),
    ('m breit', 'm wide'),
    ('Ampel', 'Traffic light'),
)


def add_line(
    figure, points, name, color, dash="solid", width=2, fill=None, fillcolor=None
) -> None:
    """Append an XY trace.

    Args: figure is Plotly; points is XY; remaining arguments define appearance.
        fillcolor sets surface opacity independently of the outline.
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
            fillcolor=fillcolor,
            connectgaps=False,
        )
    )


def translate_plot_labels(figure: go.Figure) -> None:
    """Translate existing scene figures without changing geometry or analysis data.

    Args: figure may contain cached German labels from an earlier notebook run.
    Returns: None; names, text, hover labels, titles and annotations become English.
    """
    def translate(value):
        if not isinstance(value, str):
            return value
        for source, target in _LEGACY_PLOT_LABELS:
            value = value.replace(source, target)
        return value

    for trace in figure.data:
        trace.name = translate(trace.name)
        trace.legendgroup = translate(trace.legendgroup)
        trace.hovertemplate = translate(trace.hovertemplate)
        for field in ("text", "hovertext"):
            value = getattr(trace, field)
            if isinstance(value, str):
                setattr(trace, field, translate(value))
            elif value is not None:
                setattr(trace, field, [translate(item) for item in value])
    for annotation in figure.layout.annotations or ():
        annotation.text = translate(annotation.text)
    figure.layout.title.text = translate(figure.layout.title.text)
    figure.layout.xaxis.title.text = translate(figure.layout.xaxis.title.text)
    figure.layout.yaxis.title.text = translate(figure.layout.yaxis.title.text)


def configure_legend(figure: go.Figure) -> None:
    """Show each scene category once and keep individual object entries.

    Args: figure contains the complete scene, including repeated path traces.
    Returns: None. Only display labels and legend properties change; geometry stays available.
        Related category traces toggle together through a shared legend group.
        Raw track IDs and auxiliary uncertainty/fallback entries stay out of the legend.
    """
    translate_plot_labels(figure)
    categories = {
        "Influence zone", "Lane geometry", "Intersection: planner geometry",
        "Ego: traveled path", "Object prediction", "Planned trajectory",
        "Ego", "Traffic light", "Trigger object", "Prediction near ego corridor",
    }
    seen = set()
    for trace in figure.data:
        name = trace.name or ""
        if name in ("Traffic light: planner reference point", "Traffic light"):
            trace.name = name = "Traffic light"
            trace.showlegend = True
        object_label = name.startswith("O") and name[1:].isdigit()
        region_label = name.startswith(("Nearby area (", "Ego corridor ("))
        if not (name in categories or object_label or region_label):
            trace.showlegend = False
            continue
        if trace.showlegend is False:
            continue
        trace.legendgroup = name
        trace.showlegend = name not in seen
        seen.add(name)


def object_color(analysis: AnalysisResult, row: int) -> str:
    """Choose a consistent color for an object and its associated paths.

    Args: analysis supplies recorded reasons, uncertainty and class; row selects
        an aligned object. Anchor takes priority over uncertainty and prediction.
    Returns: Hex color. Prediction means spatial proximity, not timed conflict.
    """
    reasons = analysis.reasons[row]
    if "trigger_anchor" in reasons:
        return ANCHOR_COLOR
    if analysis.uncertain[row]:
        return UNCERTAIN_COLOR
    if "predicted_path_near_corridor" in reasons:
        return PREDICTION_COLOR
    if analysis.context.geometry.objects.labels[row] in (1, 2, 3, 4):
        return VEHICLE_COLOR
    return OTHER_COLOR


def draw_regions(figure, analysis: AnalysisResult, config: PipelineConfig) -> None:
    """Draw the sector, proximity circle and reference corridor behind objects.

    Args: figure is the target; analysis supplies sector and corridor geometry;
        config supplies the same radii and widths used by the analysis.
    Returns: None. Missing corridor geometry is omitted.
    """
    cfg = config.analysis
    add_line(
        figure,
        analysis.zone,
        "Influence zone",
        "#328278",
        width=1,
        fill="toself",
        fillcolor="rgba(50,130,120,0.14)",
    )
    add_line(
        figure,
        nearby_polygon(cfg.maneuver_context_radius_m),
        f"Nearby area ({cfg.maneuver_context_radius_m:g} m)",
        "#d97706",
        width=1,
        fill="toself",
        fillcolor="rgba(245,158,11,0.10)",
    )
    geometry = analysis.context.geometry
    if geometry is None:
        return
    label = "Ego corridor"
    if geometry.corridor_source == "straight_heading_fallback":
        label += " (assumed reference heading)"
    add_line(
        figure,
        corridor_polygons(geometry.corridor, cfg.corridor_half_width_m),
        f"{label} ({2 * cfg.corridor_half_width_m:g} m wide)",
        "#3b82f6",
        width=0,
        fill="toself",
        fillcolor="rgba(59,130,246,0.22)",
    )


def draw_ego(figure, analysis: AnalysisResult, config: PipelineConfig) -> None:
    """Draw the ego footprint and heading above background geometry.

    Args: figure is the target; analysis supplies pose availability; config
        defines ego dimensions and maximum measurement age.
    Returns: None; an unavailable ego pose is not drawn.
    """
    if analysis.context.state.get("ego.motion", config.max_age_s) is None:
        return
    cfg = config.analysis
    add_line(
        figure,
        box_polygon([0, 0], 0, [cfg.ego_length_m, cfg.ego_width_m]),
        "Ego",
        EGO_COLOR,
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
        arrowcolor=EGO_COLOR,
        arrowwidth=3,
    )


def draw_color_legend(figure, analysis: AnalysisResult, rows) -> None:
    """Explain special object colors that occur in the selected plot.

    Args: figure is the target; analysis and rows identify displayed objects.
    Returns: None; legend-only marker traces do not add scene geometry.
    """
    colors = {object_color(analysis, row) for row in rows}
    for color, label in (
        (ANCHOR_COLOR, "Trigger object"),
        (PREDICTION_COLOR, "Prediction near ego corridor"),
        (UNCERTAIN_COLOR, "Uncertain geometry"),
    ):
        if color not in colors:
            continue
        figure.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                name=label,
                marker=dict(color=color, size=10),
                hoverinfo="skip",
            )
        )


def draw_markers(figure, analysis, config) -> None:
    """Draw recorded lane/intersection geometry in ego coordinates.

    Args: figure is target; analysis supplies final state; config sets freshness.
    Returns: None; unsupported marker shapes are not invented.
    """
    state = analysis.context.state
    for channel, label, color in (
        ("lanes.markers", "Lane geometry", "#999999"),
        ("traffic.intersection_markers", "Intersection: planner geometry", "#b7791f"),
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
    add_line(figure, ego_points, "Ego: traveled path", EGO_COLOR, width=3)
    geometry = analysis.context.geometry
    colors = (
        {}
        if geometry is None
        else {
            str(identity): object_color(analysis, row)
            for row, identity in enumerate(geometry.ids)
        }
    )
    for identity, points in tracks.items():
        add_line(
            figure,
            points,
            f"Track {identity[:8]}",
            colors.get(identity, HISTORY_COLOR),
            width=1,
        )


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
        color = object_color(analysis, row)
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
                textfont=dict(color=color),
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
        add_line(
            figure,
            points,
            "Object prediction",
            object_color(analysis, owner),
            dash="dot",
            width=1,
        )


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
        Returns: Plotly Figure in ego coordinates at the decision time.
        """
        if mode not in ("all", "relevant"):
            raise ValueError("mode must be all or relevant")
        figure = go.Figure()
        draw_regions(figure, analysis, self.config)
        geometry = analysis.context.geometry
        rows = np.empty(0, dtype=int)
        selected_ids = None
        if geometry is not None:
            rows = (
                np.arange(len(geometry.ids))
                if mode == "all"
                else np.flatnonzero(analysis.relevant)
            )
            selected_ids = (
                set(map(str, geometry.ids[rows])) if mode == "relevant" else None
            )
        draw_markers(figure, analysis, self.config)
        draw_history(figure, window, analysis, selected_ids, self.config)
        if geometry is not None:
            draw_predictions(figure, analysis, rows, self.config)
            label = (
                "Planned trajectory"
                if geometry.corridor_source == "planned_trajectory"
                else "Reference heading (assumed)"
            )
            add_line(figure, geometry.corridor, label, EGO_COLOR, dash="dash")
            draw_objects(figure, analysis, rows, id_map)
            if analysis.uncertain.any():
                figure.add_annotation(
                    x=0,
                    y=1,
                    xref="paper",
                    yref="paper",
                    showarrow=False,
                    text=f"{int(analysis.uncertain.sum())} objects: incomplete geometry",
                )
        draw_ego(figure, analysis, self.config)
        self._draw_traffic(figure, analysis)
        draw_color_legend(figure, analysis, rows)
        configure_legend(figure)
        figure.update_layout(
            title=f"{'Full scene' if mode == 'all' else 'Relevant scene'} · "
            f"{(window.end_ns-window.start_ns)/1e9:.2f} s observation",
            xaxis_title="Forward [m] · Ego at decision time",
            yaxis_title="Left [m]",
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
                text=["Traffic light: planner reference point"],
                textposition="top center",
                marker=dict(symbol="diamond", size=12, color="#f59e0b"),
                name="Traffic light",
            )
        )
