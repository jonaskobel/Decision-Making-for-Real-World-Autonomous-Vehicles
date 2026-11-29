"""Decision-context relevance. Geometry is evidence, not a driving permission."""

import numpy as np
from dataclasses import replace

from ..config import PipelineConfig
from ..types import SceneWindow, AnalysisResult, RelativeGeometry
from ..state.sampling import build_context, to_ego_matrix
from .geometry import sector_mask, sector_polygon, transform_points
from .map_context import UnknownMapProvider
from .traffic import evaluate_traffic_context
from .selection import select_balanced_objects, unavailable_selection


def timed_ego_path(context, config: PipelineConfig):
    """Read a future ego path only if its timing is explicitly usable.

    Args: context supplies current channels; config sets freshness.
    Returns: Absolute times and ego-relative XYZ points, or None.
    """
    state = context.state
    item = state.get("ego.trajectory", config.max_age_s)
    if item is None or item.source_ns is None:
        return None
    trajectory = item.data
    if len(trajectory.time_ns) < 2 or not np.all(np.diff(trajectory.time_ns) > 0):
        return None
    matrix = to_ego_matrix(state, item.frame_id, item.source_ns, config.max_age_s)
    if matrix is None:
        return None
    return item.source_ns + trajectory.time_ns, transform_points(
        trajectory.position, matrix
    )


def prediction_evidence(context, config: PipelineConfig) -> tuple[np.ndarray, tuple]:
    """Find spatial candidates and possible time-aligned conflicts.

    Args: context contains current predictions; config defines horizon/ego extent.
    Returns: Spatial intersection mask and per-object True/None conflict values.
        True means conservative footprint-circle overlap, not a guaranteed collision.
        None never implies a clear lane.
    """
    geometry = context.geometry
    batch = geometry.objects
    count = len(batch.ids)
    spatial, conflicts = np.zeros(count, bool), [None] * count
    item = context.state.get("objects.tracked", config.max_age_s)
    matrix = to_ego_matrix(
        context.state, item.frame_id, item.source_ns, config.max_age_s
    )
    ego_path = timed_ego_path(context, config)
    for path_index, owner in enumerate(batch.path_owner):
        start, end = batch.path_offsets[path_index : path_index + 2]
        step = batch.path_step_ns[path_index]
        if step <= 0 or batch.path_confidence[path_index] <= 0:
            continue
        times = item.source_ns + np.arange(end - start, dtype="int64") * step
        valid = (times >= context.state.timestamp_ns) & (
            times <= context.state.timestamp_ns + int(config.analysis.horizon_s * 1e9)
        )
        points = transform_points(batch.path_position[start:end], matrix)[valid]
        times = times[valid]
        if not len(points):
            continue
        radius = np.linalg.norm(geometry.dimensions[owner, :2]) / 2
        spatial[owner] |= path_near_corridor(
            points[:, :2],
            geometry.corridor,
            radius + config.analysis.corridor_half_width_m,
        )
        if ego_path is not None and possible_timed_conflict(
            points, times, ego_path, radius, config
        ):
            conflicts[owner] = True
    return spatial, tuple(conflicts)


def path_near_corridor(points: np.ndarray, corridor: np.ndarray, radius: float) -> bool:
    """Check predicted centres against a buffered polyline.

    Args: points/corridor are XY arrays; radius includes object extent and margin.
    Returns: Whether any point lies within the radius; no timing is implied.
    """
    for start, end in zip(corridor[:-1], corridor[1:]):
        delta = end - start
        denominator = float(delta @ delta)
        if denominator < 1e-12:
            continue
        t = np.clip((points - start) @ delta / denominator, 0, 1)
        distance = np.linalg.norm(points - (start + t[:, None] * delta), axis=1)
        if np.any(distance <= radius):
            return True
    return False


def possible_timed_conflict(points, times, ego_path, object_radius, config) -> bool:
    """Check conservative bounding circles at common prediction times.

    Args: points/times describe one prediction; ego_path is timed ego geometry;
        object_radius bounds its footprint; config supplies ego dimensions.
    Returns: True for a possible overlap; false is not exported as clearance.
    """
    ego_times, ego_points = ego_path
    valid = (times >= ego_times[0]) & (times <= ego_times[-1])
    if not valid.any():
        return False
    # Subtract a common int64 origin before interpolation to preserve precision.
    origin = int(ego_times[0])
    query = (times[valid] - origin) / 1e9
    axis = (ego_times - origin) / 1e9
    ego_xy = np.column_stack(
        [np.interp(query, axis, ego_points[:, dim]) for dim in (0, 1)]
    )
    ego_radius = np.hypot(config.analysis.ego_length_m, config.analysis.ego_width_m) / 2
    return bool(
        np.any(
            np.linalg.norm(points[valid, :2] - ego_xy, axis=1)
            <= object_radius + ego_radius
        )
    )


class EgoPathAnalyzer:
    """Relevance analysis.

    Args: config defines geometry/quality; map_provider supplies optional semantics.
    """

    def __init__(self, config: PipelineConfig, map_provider=None):
        """Store dependencies. Args: config and optional MapProvider. Returns: None."""
        self.config = config
        self.map_provider = map_provider or UnknownMapProvider()

    def analyze(self, window: SceneWindow, history) -> AnalysisResult:
        """Analyze a causal decision window.

        Args: window is immutable history; history supplies motion durations.
        Returns: One result shared by summary and both plots.
        """
        context = build_context(window.final_state, history, self.config)

        geometry = context.geometry

        map_context = self.map_provider.context(window.final_state)

        traffic = evaluate_traffic_context(
            window.final_state, map_context, self.config.max_age_s
        )
        zone = sector_polygon(
            self.config.analysis.opening_angle_deg, self.config.analysis.radius_m
        )
        if geometry is None:
            result = unknown_analysis(context, traffic, map_context, zone, self.config)
            if self.config.analysis.selection_policy == "balanced":
                observed = result.context.geometry
                result = replace(result, selection=unavailable_selection(
                    0 if observed is None else len(observed.ids), self.config.analysis,
                ))
            return result

        cfg = self.config.analysis
        sector = sector_mask(geometry.position, cfg.opening_angle_deg, cfg.radius_m)

        nearby = (geometry.distance <= cfg.maneuver_context_radius_m) & np.isin(
            geometry.objects.labels, (1, 2, 3, 4, 5, 6)
        )

        spatial, conflicts = prediction_evidence(context, self.config)

        anchor_ids = () if window.event is None else window.event.result.anchors
        anchors = np.isin(geometry.ids, anchor_ids)

        # Objects get choosen when one of the following conditions ist TRUE:

        # Sektor: Objektzentrum innerhalb von 100° Öffnungswinkel und 60 m Radius.
        # Nähe: Fahrzeug einschließlich Fahrrad innerhalb von 30 m, unabhängig von der Richtung.
        # Korridor: Objektfläche überschneidet den Ego-Referenzkorridor.
        # Prognose: Vorhergesagter Objektpfad liegt räumlich nahe am Korridor.
        # Anker: Objekt hat die bestätigte Trigger-Episode ausgelöst.

        # => Export: Objekt ist im JSON und Relevanzplot enthalten.

        relevant = geometry.valid & (
            sector | nearby | geometry.corridor_overlap | spatial | anchors
        )

        # translate the reasons in readable markings
        reasons = build_reasons(geometry, sector, nearby, spatial, anchors, conflicts)
        selection = {}
        if cfg.selection_policy == "balanced":
            relevant, selection = select_balanced_objects(
                geometry, sector, nearby, spatial, anchors, conflicts, cfg,
            )
            reasons = balanced_reasons(geometry, reasons, relevant, selection, cfg)

        return AnalysisResult(
            context,
            relevant,
            ~geometry.valid,
            reasons,
            conflicts,
            traffic,
            map_context,
            zone,
            selection,
        )


def balanced_reasons(geometry, reasons, relevant, selection, config) -> tuple:
    """Label selected supplementary actors without claiming a stopping cause."""
    context_ids = set(selection["context_track_ids"])
    result = list(reasons)
    for row in np.flatnonzero(relevant):
        if str(geometry.ids[row]) not in context_ids:
            continue
        nearby = geometry.distance[row] <= config.maneuver_context_radius_m
        reason = "balanced_nearby_context" if nearby else "balanced_sector_context"
        result[row] = (*result[row], reason)
    return tuple(result)


def unknown_analysis(context, traffic, map_context, zone, config) -> AnalysisResult:
    """Retain fresh observations even when their coordinate relation is unknown.

    Args: context lacks usable geometry; traffic/map_context/zone are already
        prepared; config bounds observation freshness.
    Returns: Uncertain object records with null distances rather than silent omission.
    """
    item = context.state.get("objects.tracked", config.max_age_s)
    if item is None:
        return AnalysisResult(
            context,
            np.zeros(0, bool),
            np.zeros(0, bool),
            (),
            (),
            traffic,
            map_context,
            zone,
        )
    batch = item.data
    count = len(batch.ids)
    geometry = RelativeGeometry(
        batch.ids,
        np.full((count, 3), np.nan),
        np.linalg.norm(batch.velocity[:, :2], axis=1),
        np.full(count, np.nan),
        np.full(count, np.nan),
        batch.dimensions,
        np.zeros(count, bool),
        np.zeros(count, bool),
        "unavailable",
        np.empty((0, 2)),
        batch,
    )
    context = replace(context, geometry=geometry)
    reasons = tuple(("coordinate_relation_unavailable",) for _ in batch.ids)
    return AnalysisResult(
        context,
        np.zeros(count, bool),
        np.ones(count, bool),
        reasons,
        (None,) * count,
        traffic,
        map_context,
        zone,
    )


def build_reasons(geometry, sector, nearby, spatial, anchors, conflicts) -> tuple:
    """Attach stable reason codes to aligned observations.

    Args: geometry and masks describe the same rows; conflicts contains True/None.
    Returns: Per-object tuples of reasons.
    """
    result = []
    for row in range(len(geometry.ids)):
        flags = {
            "inside_influence_sector": sector[row],
            "nearby_maneuver_context": nearby[row],
            "occupies_reference_corridor": geometry.corridor_overlap[row],
            "predicted_path_near_corridor": spatial[row],
            "possible_timed_conflict": conflicts[row] is True,
            "trigger_anchor": anchors[row],
            "invalid_geometry": not geometry.valid[row],
        }
        result.append(tuple(name for name, enabled in flags.items() if enabled))
    return tuple(result)
