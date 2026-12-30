"""Explicit optional actor budgets; geometry is context, never driving clearance."""

import numpy as np


REGION_ORDER = ("left", "right", "rear", "front")


def actor_region(position) -> str:
    """Partition ego-relative XY into four non-lane spatial regions."""
    forward, left = position[:2]
    if abs(left) > abs(forward):
        return "left" if left > 0 else "right"
    return "front" if forward >= 0 else "rear"


def direct_order(geometry, rows, anchors, conflicts, spatial) -> list[int]:
    """Rank direct actors by explicit evidence, distance and stable track ID."""
    def priority(row):
        return (
            not bool(anchors[row]), conflicts[row] is not True,
            not bool(geometry.corridor_overlap[row]), not bool(spatial[row]),
            float(geometry.distance[row]), str(geometry.ids[row]),
        )
    return sorted(map(int, rows), key=priority)


def context_order(geometry, rows) -> list[int]:
    """Round-robin nearby context across regions, including pedestrians/bicycles.

    Within a region vulnerable-road-user classes precede other actors, followed
    by distance and track ID. Region labels are geometric, not lane assignments.
    """
    def priority(row):
        vulnerable = int(geometry.objects.labels[row]) in (6, 7)
        return (not vulnerable, float(geometry.distance[row]), str(geometry.ids[row]))

    ordered = sorted(map(int, rows), key=priority)
    groups = {region: [] for region in REGION_ORDER}
    for row in ordered:
        groups[actor_region(geometry.position[row])].append(row)
    result = []
    depth = max((len(group) for group in groups.values()), default=0)
    for index in range(depth):
        result.extend(groups[region][index] for region in REGION_ORDER
                      if index < len(groups[region]))
    return result


def choose_rows(direct: list[int], context: list[int], budget: int, quota: int) -> tuple[list[int], list[int]]:
    """Reserve available context slots, then fill unused capacity from either group."""
    context_capacity = budget - int(bool(direct))
    context_count = min(quota, len(context), context_capacity)
    direct_count = min(len(direct), budget - context_count)
    context_count = min(len(context), budget - direct_count)
    direct_count = min(len(direct), budget - context_count)
    return direct[:direct_count], context[:context_count]


def selection_metadata(geometry, eligible, direct, selected_direct, selected_context, config) -> dict:
    """Describe exactly which observations the experimental budget retained."""
    selected_rows = set(selected_direct) | set(selected_context)
    rows = list(map(int, np.flatnonzero(eligible)))
    return {
        "policy": "balanced", "status": "available", "reason": None,
        "observed_count": len(geometry.ids),
        "eligible_count": len(rows),
        "selected_count": len(selected_rows),
        "omitted_count": len(rows) - len(selected_rows),
        "unselected_observed_count": len(geometry.ids) - len(selected_rows),
        "excluded_invalid_count": int((~geometry.valid).sum()),
        "direct_eligible_count": int(direct.sum()),
        "context_eligible_count": int((eligible & ~direct).sum()),
        "direct_selected_count": len(selected_direct),
        "context_selected_count": len(selected_context),
        "max_selected_objects": config.max_selected_objects,
        "context_object_quota": config.context_object_quota,
        "direct_track_ids": [str(geometry.ids[row]) for row in selected_direct],
        "context_track_ids": [str(geometry.ids[row]) for row in selected_context],
        "omitted_track_ids": [str(geometry.ids[row]) for row in rows if row not in selected_rows],
        "context_region_order": list(REGION_ORDER),
        "context_ranking": "regional_round_robin_vulnerable_first_then_distance_track_id",
    }


def select_balanced_objects(geometry, sector, nearby, spatial, anchors, conflicts, config) -> tuple[np.ndarray, dict]:
    """Select direct and supplementary actors under one explicit analysis budget.

    Args: masks and geometry align with the observed batch; config is AnalysisConfig.
    Returns: Boolean mask in original observation order plus auditable metadata.
    Trigger results, observations and the original masks are never modified.
    """
    general_nearby = geometry.distance <= config.maneuver_context_radius_m
    conflict = np.array([value is True for value in conflicts], dtype=bool)
    direct = geometry.valid & (geometry.corridor_overlap | spatial | anchors | conflict)
    eligible = geometry.valid & (sector | nearby | general_nearby | direct)
    primary = direct_order(geometry, np.flatnonzero(direct), anchors, conflicts, spatial)
    supplemental = context_order(geometry, np.flatnonzero(eligible & ~direct))
    chosen_direct, chosen_context = choose_rows(
        primary, supplemental, config.max_selected_objects, config.context_object_quota,
    )
    selected = np.zeros(len(geometry.ids), dtype=bool)
    selected[chosen_direct + chosen_context] = True
    metadata = selection_metadata(
        geometry, eligible, direct, chosen_direct, chosen_context, config,
    )
    return selected, metadata


def unavailable_selection(observed_count: int, config) -> dict:
    """Explain absent geometry without interpreting unknown actors as a clear scene."""
    return {
        "policy": "balanced", "status": "unavailable", "reason": "geometry_unavailable",
        "observed_count": observed_count, "eligible_count": 0, "selected_count": 0,
        "omitted_count": 0, "unselected_observed_count": observed_count,
        "excluded_invalid_count": observed_count,
        "direct_eligible_count": 0, "context_eligible_count": 0,
        "direct_selected_count": 0, "context_selected_count": 0,
        "max_selected_objects": config.max_selected_objects,
        "context_object_quota": config.context_object_quota,
        "direct_track_ids": [], "context_track_ids": [], "omitted_track_ids": [],
    }
