"""Separate observed signals, lane association and planner stop evidence."""

import math

from ..types import SceneState


def signal_state(signals: tuple, group_id: str | None) -> str | None:
    """Read the color of an explicitly associated group.

    Args: signals are grouped raw observations; group_id comes from map context.
    Returns: red/amber/green only for a single unambiguous solid circular signal.
    """
    if group_id is None:
        return None
    matches = [
        s for s in signals if s["id"] == str(group_id) and s["schema"] == "group"
    ]
    colors = set()
    for signal in matches:
        for element in signal["elements"]:
            # Autoware TrafficLightElement constants: CIRCLE=1, SOLID_ON=2.
            if (
                element["shape"] == 1
                and element["status"] == 2
                and element["confidence"] > 0
            ):
                colors.add(element["color"])
    if len(colors) != 1:
        return None
    return {1: "red", 2: "amber", 3: "green"}.get(next(iter(colors)))


def evaluate_traffic_context(
    state: SceneState, map_context: dict, max_age_s: float
) -> dict:
    """Collect traffic evidence without inventing stop-line associations.

    Args: state is causal; map_context may associate signals; max_age_s limits data age.
    Returns: LLM traffic_signal plus raw observations/planner evidence and intersection context.
    """
    signal_update = state.get("traffic.signals", max_age_s)
    signals = () if signal_update is None else signal_update.data
    factor_update = state.get("traffic.planning_factors", max_age_s)
    factors = () if factor_update is None else factor_update.data
    candidates = [
        f
        for f in factors
        if f["behavior"] == "traffic-signal"
        and math.isfinite(f["distance_m"])
        and f["distance_m"] >= 0
    ]
    nearest = min(candidates, key=lambda f: f["distance_m"], default=None)
    markers = state.get("traffic.intersection_markers")
    return {
        "traffic_signal": {
            "state": signal_state(signals, map_context.get("signal_group_id")),
            "distance_to_stop_line_m": map_context.get("distance_to_stop_line_m"),
            "planner_reference_distance_m": (
                None if nearest is None else nearest["distance_m"]
            ),
            "planner_reference": nearest,
            "observations": signals,
            "associated_with_ego": map_context.get("signal_group_id") is not None,
        },
        "intersection": {
            **map_context.get("intersection", {}),
            "planner_geometry_available": bool(markers and markers.data),
        },
    }
