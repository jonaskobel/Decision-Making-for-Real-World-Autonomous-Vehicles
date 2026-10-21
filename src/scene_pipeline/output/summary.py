"""Deterministic LLM scene description with explicit unknowns and units."""

import math
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from ..config import PipelineConfig
from ..extraction.objects import CLASS_NAMES
from ..types import AnalysisResult, SceneWindow


def finite(value) -> float | None:
    """Normalize a scalar.

    Args: value is numeric or None.
    Returns: Finite Python float or None.
    """
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def describe_object(
    row: int, short_id: str, analysis: AnalysisResult, config: PipelineConfig
) -> dict:
    """Build one object record.

    Args: row selects geometry; short_id is sample-local; analysis/config supply evidence.
    Returns: JSON-compatible object description; distance is XY centre-to-reference.
    """
    geometry = analysis.context.geometry
    track_id = str(geometry.ids[row])
    label = int(geometry.objects.labels[row])
    duration = analysis.context.history.motion_duration(
        track_id,
        analysis.context.state.timestamp_ns,
        config.stopped.max_stationary_speed_mps,
    )
    valid = bool(geometry.valid[row])
    speed = finite(geometry.speed[row])
    lane = analysis.map_context.get("object_lanes", {}).get(track_id)
    longitudinal = None
    if valid:
        velocity = geometry.objects.velocity[row]
        yaw = geometry.yaw[row]
        longitudinal = finite(velocity[0] * np.cos(yaw) - velocity[1] * np.sin(yaw))
    return {
        "id": short_id,
        "class": CLASS_NAMES[label] if 0 <= label < len(CLASS_NAMES) else "UNKNOWN",
        "distance_m": finite(geometry.distance[row]),
        "relative_position_m": {
            "forward": finite(geometry.position[row, 0]),
            "left": finite(geometry.position[row, 1]),
        },
        "lane": lane,
        "speed_mps": speed,
        "longitudinal_velocity_mps": longitudinal,
        "stationary_for_s": finite(duration),
        "stationary_duration_is_lower_bound": True,
        "blocks_ego_corridor": bool(geometry.corridor_overlap[row]) if valid else None,
        "predicted_conflict": analysis.predicted_conflict[row],
        "activity_cues": [],
        "relevance": {
            "status": "unknown" if analysis.uncertain[row] else "relevant",
            "reasons": list(analysis.reasons[row]),
        },
    }


class SummaryBuilder:
    """JSON preparation.

    Args: config defines duration thresholds and data freshness.
    """

    def __init__(self, config: PipelineConfig):
        """Store config. Args: config is PipelineConfig. Returns: None."""
        self.config = config

    def build(self, window: SceneWindow, analysis: AnalysisResult) -> tuple[dict, dict]:
        """Build the LLM schema and ID map.

        Args: window gives cutoff/provenance; analysis supplies all semantic results.
        Returns: (scene dictionary, short-ID-to-original-track-ID mapping).
        """
        context = analysis.context
        motion = context.state.get("ego.motion", self.config.max_age_s)
        gear = context.state.get("ego.gear", self.config.max_age_s)
        speed = (
            None if motion is None else finite(np.linalg.norm(motion.data.velocity[:2]))
        )
        rows = np.flatnonzero(analysis.relevant)
        mapping = {
            f"O{i+1}": str(context.geometry.ids[row]) for i, row in enumerate(rows)
        }
        objects = [
            describe_object(row, f"O{i+1}", analysis, self.config)
            for i, row in enumerate(rows)
        ]
        waiting = context.history.motion_duration(
            "__ego__", window.end_ns, self.config.stopped.max_stationary_speed_mps
        )
        blockers = [
            obj["id"]
            for obj in objects
            if obj["blocks_ego_corridor"] is True
            and obj["speed_mps"] is not None
            and obj["speed_mps"] <= self.config.stopped.max_stationary_speed_mps
            and obj["relative_position_m"]["forward"] > 0
        ]
        blockers.sort(
            key=lambda identity: next(
                o["distance_m"] for o in objects if o["id"] == identity
            )
        )
        summary = {
            "schema_version": "1.0",
            "decision_time_ns": str(window.end_ns),
            "route": analysis.map_context["route"],
            "left_lane": analysis.map_context["left_lane"],
            "ego": {
                "speed_mps": speed,
                "gear": None if gear is None else gear.data["name"],
            },
            "objects": objects,
            "traffic_signal": analysis.traffic["traffic_signal"],
            "intersection": analysis.traffic["intersection"],
            "ego_waiting": {
                "time_waiting_in_seconds": finite(waiting),
                "duration_is_lower_bound": True,
                "blocking_object_id": blockers[0] if blockers else None,
                "blocking_object_ids": blockers,
                "causal_relationship": "not_established",
            },
            "analysis": {
                "corridor_source": (
                    None
                    if context.geometry is None
                    else context.geometry.corridor_source
                ),
                "distance_reference": "ego_pose_reference_to_object_center_xy",
                "blocking_definition": "bounding_rectangle_overlaps_reference_corridor",
                "conflict_definition": "possible_time_aligned_bounding_circle_overlap",
                "horizon_s": self.config.analysis.horizon_s,
                "map_available": analysis.map_context.get("available", False),
            },
        }
        validate_summary(summary)
        return summary, mapping


def validate_summary(summary: dict) -> None:
    """Validate output references and numeric consistency.

    Args: summary is the generated scene dictionary.
    Returns: None. Raises: ValueError for invalid or inconsistent data.
    """
    canonical = json.loads(json.dumps(summary, allow_nan=False))
    errors = list(scene_validator().iter_errors(canonical))
    if errors:
        error = errors[0]
        path = ".".join(map(str, error.absolute_path)) or "scene"
        raise ValueError(f"{path}: {error.message}")
    ids = [obj["id"] for obj in summary["objects"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate output object IDs")
    primary = summary["ego_waiting"]["blocking_object_id"]
    if primary is not None and primary not in summary["ego_waiting"]["blocking_object_ids"]:
        raise ValueError("Primary blocker must occur in blocking_object_ids")
    for identity in summary["ego_waiting"]["blocking_object_ids"]:
        if identity not in ids:
            raise ValueError("Blocking object reference does not exist")
    for obj in summary["objects"]:
        if obj["speed_mps"] is not None and obj["speed_mps"] < 0:
            raise ValueError("speed_mps is a magnitude, not signed velocity")
        if obj["stationary_for_s"] is not None and obj["stationary_for_s"] < 0:
            raise ValueError("stationary_for_s must be nonnegative")


@lru_cache(maxsize=1)
def scene_validator():
    """Compile the bundled output schema once.

    Returns: jsonschema Draft202012Validator.
    """
    from jsonschema import Draft202012Validator

    schema = json.loads(Path(__file__).with_name("scene.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)
