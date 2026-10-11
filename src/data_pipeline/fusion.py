"""Evidence-grounded snapshot fusion, independent of bag IO and model runtimes.

Unknown lane legality/map context remains None. "blocks_ego_corridor" means
footprint overlap with a configured geometric reference corridor, NOT that an
entire lane/route is impassable. Speeds are nonnegative magnitudes.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from collections import Counter
from typing import Any, Mapping
import math
import numpy as np

from .fusion_geometry import (
    finite,
    xy,
    path_xy,
    project,
    clip_path,
    footprint,
    corridor_overlap,
)

NS = 1_000_000_000
TOPICS = {
    "ego": "/localization/kinematic_state",
    "tracks": "/perception/object_recognition/tracking/objects",
    "mode": "/control/vehicle_cmd_gate/operation_mode",
    "gate": "/control/current_gate_mode",
    "gear": "/vehicle/status/gear_status",
    "reference": "/planning/path_reference/static_obstacle_avoidance",
    "cruise": "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/marker",
    "avoidance": "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/info/static_obstacle_avoidance",
    "signals": "/perception/traffic_light_recognition/traffic_signals",
    "camera": "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed",
}
MARKER_ROLES = {
    "obstacles_to_stop": "planner_stop_target",
    "obstacles_to_cruise": "planner_follow_target",
    "obstacles_to_slow_down": "planner_slow_down_target",
    "avoidable_target_objects_cube": "planner_avoidance_target",
    "unavoidable_target_objects_cube": "planner_unavoidable_target",
    "stop_target": "planner_avoidance_stop_target",
}
CLASS_NAMES = {
    0: "UNKNOWN",
    1: "CAR",
    2: "TRUCK",
    3: "BUS",
    4: "TRAILER",
    5: "MOTORCYCLE",
    6: "BICYCLE",
    7: "PEDESTRIAN",
}
GEAR_NAMES = {
    0: "NONE",
    1: "NEUTRAL",
    2: "DRIVE",
    20: "REVERSE",
    21: "REVERSE_2",
    22: "PARK",
    23: "LOW",
    24: "LOW_2",
    **{n: f"DRIVE_{n-1}" for n in range(3, 20)},
}


@dataclass(frozen=True)
class FusionConfig:
    max_age_s: float = 0.3
    match_radius_m: float = 2.0
    ambiguity_margin_m: float = 0.75
    corridor_half_width_m: float = 1.5
    stationary_speed_mps: float = 0.3
    lookahead_m: float = 40.0
    max_objects: int | None = None
    retain_nearby_without_reference: bool = True

    def __post_init__(self):
        for key in (
            "max_age_s",
            "match_radius_m",
            "corridor_half_width_m",
            "lookahead_m",
        ):
            value = getattr(self, key)
            if isinstance(value, bool) or finite(value) is None or value <= 0:
                raise ValueError(f"{key} must be finite and positive")
        for key in ("ambiguity_margin_m", "stationary_speed_mps"):
            value = getattr(self, key)
            if isinstance(value, bool) or finite(value) is None or value < 0:
                raise ValueError(f"{key} must be finite and nonnegative")
        if self.max_objects is not None and (
            isinstance(self.max_objects, bool)
            or not isinstance(self.max_objects, int)
            or self.max_objects < 1
        ):
            raise ValueError("max_objects must be a positive integer or None")
        if not isinstance(self.retain_nearby_without_reference, bool):
            raise ValueError("retain_nearby_without_reference must be bool")


@dataclass(frozen=True)
class Sample:
    arrival_ns: int
    source_ns: int
    frame_id: str | None
    data: Mapping[str, Any]


@dataclass
class SnapshotWindow:
    start_ns: int
    end_ns: int
    history_start_ns: int
    samples: dict[str, list[Sample]] = field(default_factory=dict)
    missing_topics: list[str] = field(default_factory=list)
    camera_rgb: Any = field(default=None, repr=False)
    camera_info: dict = field(default_factory=dict)
    rejected_samples: dict = field(default_factory=dict)

    def __post_init__(self):
        if not 0 <= self.history_start_ns <= self.start_ns < self.end_ns:
            raise ValueError("Expected 0 <= history_start <= start < end")
        for samples in self.samples.values():
            if any(b.arrival_ns < a.arrival_ns for a, b in zip(samples, samples[1:])):
                raise ValueError("Samples must be in recording-time order")


@dataclass
class FusionResult:
    all_objects: list[dict]
    llm_input: dict
    associations: list[dict]


def json_safe(value):
    if isinstance(value, Mapping):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list, np.ndarray)):
        return [json_safe(v) for v in value]
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def fresh(sample, end_ns, max_age_s, *, source_time=True):
    arrival_age = end_ns - sample.arrival_ns
    if not 0 < arrival_age <= max_age_s * NS:
        return False
    return not source_time or (
        sample.source_ns > 0 and 0 <= end_ns - sample.source_ns <= max_age_s * NS
    )


def latest(window, alias, config):
    samples = [s for s in window.samples.get(alias, ()) if s.arrival_ns < window.end_ns]
    if not samples:
        return None
    sample = samples[-1]
    # Status stamps may describe the last state change; receipt freshness is
    # used for these periodic status reports and explicitly documented.
    return (
        sample
        if fresh(
            sample,
            window.end_ns,
            config.max_age_s,
            source_time=alias not in ("mode", "gate", "gear", "cruise", "avoidance"),
        )
        else None
    )


def observed_run(samples, predicates, max_age_s):
    """Duration of the trailing positive run; censor at gaps and unknowns."""
    if not samples or predicates[-1] is None:
        return None, True
    if not predicates[-1]:
        return 0.0, False
    j = len(samples) - 1
    while j > 0 and predicates[j - 1] is True:
        ds = (samples[j].source_ns - samples[j - 1].source_ns) / NS
        da = (samples[j].arrival_ns - samples[j - 1].arrival_ns) / NS
        if not 0 < ds <= max_age_s or not 0 < da <= max_age_s:
            break
        j -= 1
    start_observed = (
        j > 0
        and predicates[j - 1] is False
        and 0 < (samples[j].source_ns - samples[j - 1].source_ns) / NS <= max_age_s
        and 0 < (samples[j].arrival_ns - samples[j - 1].arrival_ns) / NS <= max_age_s
    )
    duration = max(0.0, (samples[-1].source_ns - samples[j].source_ns) / NS)
    return duration, not start_observed


def _track_history(window, track_id, config):
    samples = [
        s for s in window.samples.get("tracks", ()) if s.arrival_ns < window.end_ns
    ]
    lows, stationary = [], []
    gaps = 0
    was_present = False
    absent = False
    previous = None
    last_flag = None
    last_speed = None
    for s in samples:
        healthy = fresh(s, s.arrival_ns + 1, config.max_age_s)
        if previous and not (
            0 < (s.arrival_ns - previous.arrival_ns) / NS <= config.max_age_s
            and 0 < (s.source_ns - previous.source_ns) / NS <= config.max_age_s
        ):
            absent = False
            was_present = False
        obj = next(
            (o for o in s.data.get("objects", ()) if o["object_id"] == track_id), None
        )
        if obj is None or not healthy:
            lows.append(None)
            stationary.append(None)
            if healthy and was_present:
                absent = True
            if not healthy:
                was_present = False
                absent = False
        else:
            if absent and was_present:
                gaps += 1
            absent = False
            was_present = True
            last_speed = finite(obj.get("speed_xy_mps"))
            last_flag = obj.get("is_stationary_reported")
            low = (
                last_speed <= config.stationary_speed_mps
                if last_speed is not None
                else None
            )
            lows.append(low)
            # A disagreement is unknown, not "moving" or "stationary".
            stationary.append(
                low if isinstance(last_flag, bool) and low == last_flag else None
            )
        previous = s
    duration, censored = observed_run(samples, stationary, config.max_age_s)
    low_duration, low_censored = observed_run(samples, lows, config.max_age_s)
    disagreement = (
        bool((last_speed <= config.stationary_speed_mps) != last_flag)
        if last_speed is not None and isinstance(last_flag, bool)
        else None
    )
    return {
        "stationary_for_s": duration,
        "stationary_duration_is_lower_bound": censored,
        "low_speed_observed_s": low_duration,
        "low_speed_duration_is_lower_bound": low_censored,
        "stationary_reported": last_flag,
        "stationary_evidence_disagreement": disagreement,
        "observed_track_gap_count": gaps,
    }


def _markers(sample, end_ns, config):
    """Fresh last-batch evidence, not a full incremental RViz scene."""
    state = {}
    for marker in sample.data.get("markers", ()):
        key = (marker["namespace"], marker["id"])
        action = marker["action"]
        if action == 3:
            state.clear()
        elif action == 2:
            state.pop(key, None)
        elif action == 0:
            state[key] = marker
    for marker in state.values():
        stamp = marker["header"]["stamp_ns"]
        life = marker.get("lifetime_ns", 0)
        age = end_ns - stamp
        if (
            stamp > 0
            and 0 <= age <= config.max_age_s * NS
            and (life <= 0 or age < life)
        ):
            yield marker


def associate(window, objects, track_sample, config):
    if track_sample is None:
        return []
    rows = []
    for alias in ("cruise", "avoidance"):
        batch = latest(window, alias, config)
        if batch is None:
            continue
        markers = list(_markers(batch, window.end_ns, config))
        details = {
            m["id"]: m["text"]
            for m in markers
            if m["namespace"].endswith("_info_reason")
        }
        for marker in markers:
            role = MARKER_ROLES.get(marker["namespace"])
            if role is None:
                continue
            row = {
                "topic": TOPICS[alias],
                "namespace": marker["namespace"],
                "marker_id": marker["id"],
                "track_id": None,
                "role": role,
                "status": "unmatched",
                "match_distance_m": None,
                "detail": details.get(marker["id"]),
            }
            p = xy(marker["pose"])
            if (
                marker["header"]["frame_id"] != track_sample.frame_id
                or not track_sample.frame_id
            ):
                row["status"] = "frame_mismatch"
            elif (
                abs(marker["header"]["stamp_ns"] - track_sample.source_ns)
                > config.max_age_s * NS
            ):
                row["status"] = "time_mismatch"
            elif p is None:
                row["status"] = "invalid_position"
            else:
                candidates = sorted(
                    (float(np.linalg.norm(xy(o["pose"]) - p)), o["object_id"])
                    for o in objects
                    if xy(o["pose"]) is not None
                )
                if not candidates:
                    row["status"] = "no_valid_tracks"
                else:
                    distance, track_id = candidates[0]
                    row["match_distance_m"] = distance
                    if distance > config.match_radius_m:
                        row["status"] = "too_far"
                    elif (
                        len(candidates) > 1
                        and candidates[1][0] - distance <= config.ambiguity_margin_m
                    ):
                        row["status"] = "ambiguous"
                    else:
                        row.update(status="matched", track_id=track_id)
            rows.append(row)
    counts = Counter(
        (r["topic"], r["namespace"], r["track_id"]) for r in rows if r["track_id"]
    )
    for row in rows:
        if (
            row["track_id"]
            and counts[(row["topic"], row["namespace"], row["track_id"])] > 1
        ):
            row.update(status="duplicate_assignment", track_id=None)
    return rows


def _signals(sample):
    observations = []
    colors = {0: "unknown", 1: "red", 2: "amber", 3: "green", 4: "white"}
    if sample:
        for signal in sample.data.get("signals", ()):
            observations.append(
                {
                    "group_id": signal["traffic_light_group_id"],
                    "elements": [
                        {
                            "color": colors.get(e["color"], "unknown"),
                            "shape_code": e["shape"],
                            "status_code": e["status"],
                            "confidence": e["confidence"],
                        }
                        for e in signal["elements"]
                    ],
                }
            )
    # Even one green signal cannot be assigned to ego without map/route association.
    return {
        "state": None,
        "distance_to_stop_line_m": None,
        "observed_signals": observations,
        "reason": "ego_signal_map_association_unavailable",
    }


def fuse_snapshot(
    window: SnapshotWindow, config: FusionConfig | None = None
) -> FusionResult:
    config = config or FusionConfig()
    current = {a: latest(window, a, config) for a in TOPICS if a != "camera"}
    track_sample = current["tracks"]
    objects = list(track_sample.data.get("objects", ())) if track_sample else []
    ids = [o["object_id"] for o in objects]
    if len(ids) != len(set(ids)) or any(not i for i in ids):
        raise ValueError("Duplicate or missing tracking UUID in snapshot")
    ego = current["ego"]
    ex = finite(ego.data.get("position_x")) if ego else None
    ey = finite(ego.data.get("position_y")) if ego else None
    ego_xy = np.array([ex, ey]) if ex is not None and ey is not None else None
    vx = finite(ego.data.get("longitudinal_velocity")) if ego else None
    vy = finite(ego.data.get("lateral_velocity")) if ego else None
    ego_speed = float(np.hypot(vx, vy)) if vx is not None and vy is not None else None
    compatible = bool(
        ego
        and track_sample
        and ego.frame_id
        and ego.frame_id == track_sample.frame_id
        and abs(ego.source_ns - track_sample.source_ns) <= config.max_age_s * NS
    )
    ref = current["reference"]
    path = None
    if (
        compatible
        and ref
        and ref.frame_id == ego.frame_id
        and abs(ref.source_ns - track_sample.source_ns) <= config.max_age_s * NS
    ):
        path = path_xy(ref.data.get("points", ()))
    ego_s = (
        project(ego_xy, path)[0] if ego_xy is not None and path is not None else None
    )
    corridor = (
        clip_path(path, ego_s, ego_s + config.lookahead_m)
        if ego_s is not None
        else None
    )
    associations = associate(window, objects, track_sample, config)
    identifiers = {uid: f"O{i+1}" for i, uid in enumerate(sorted(ids))}
    all_objects = []
    for obj in sorted(objects, key=lambda o: o["object_id"]):
        uid = obj["object_id"]
        center = xy(obj["pose"])
        distance = (
            float(np.linalg.norm(center - ego_xy))
            if compatible and center is not None and ego_xy is not None
            else None
        )
        labels = [
            c
            for c in obj.get("classification", ())
            if finite(c["probability"]) is not None
        ]
        label = max(labels, key=lambda c: c["probability"]) if labels else None
        matches = [
            r for r in associations if r["track_id"] == uid and r["status"] == "matched"
        ]
        roles = sorted({r["role"] for r in matches})
        reasons = list(roles)
        overlap = None
        candidate = None
        along = lateral = None
        if corridor is not None and center is not None:
            s, lateral = project(center, path)
            along = s - ego_s
            overlap = corridor_overlap(
                footprint(obj), corridor, config.corridor_half_width_m
            )
            dims = obj.get("shape", {}).get("dimensions_m", {})
            dx, dy = finite(dims.get("x")), finite(dims.get("y"))
            if dx is not None and dy is not None and min(dx, dy) > 0:
                radius = float(np.hypot(dx, dy) / 2)
                candidate = (
                    project(center, corridor)[1]
                    <= config.corridor_half_width_m + radius
                )
            if overlap:
                reasons.append("reference_corridor_overlap")
            elif candidate:
                reasons.append("conservative_corridor_candidate")
        elif (
            config.retain_nearby_without_reference
            and distance is not None
            and distance <= config.lookahead_m
        ):
            reasons.append("nearby_actor_without_reference")
        priority = (
            0
            if any("stop_target" in r for r in roles)
            else 1 if overlap else 2 if candidate else 3 if roles else 4
        )
        all_objects.append(
            {
                "id": identifiers[uid],
                "track_id": uid,
                "class": (
                    CLASS_NAMES.get(label["label"], "UNKNOWN") if label else "UNKNOWN"
                ),
                "class_confidence": label["probability"] if label else None,
                "distance_m": distance,
                "lane": None,
                "speed_mps": finite(obj.get("speed_xy_mps")),
                **_track_history(window, uid, config),
                "blocks_ego_corridor": overlap,
                "activity_cues": [],
                "activity_cues_status": "not_evaluated",
                "reference_corridor_candidate": candidate,
                "path_longitudinal_distance_m": along,
                "path_lateral_distance_m": lateral,
                "position": (
                    {
                        "x": float(center[0]),
                        "y": float(center[1]),
                        "frame_id": track_sample.frame_id,
                    }
                    if center is not None
                    else None
                ),
                "relevance_reasons": sorted(set(reasons)),
                "is_relevant": bool(reasons),
                "priority_group": priority,
                "planner_details": sorted(
                    {
                        r["detail"]
                        for r in matches
                        if isinstance(r["detail"], str)
                        and r["detail"] not in ("", "NONE")
                    }
                ),
                "marker_match_distance_m": max(
                    (r["match_distance_m"] for r in matches), default=None
                ),
            }
        )
    relevant = sorted(
        (o for o in all_objects if o["is_relevant"]),
        key=lambda o: (
            o["priority_group"],
            o["distance_m"] if o["distance_m"] is not None else math.inf,
            o["track_id"],
        ),
    )
    # Determine blocker ambiguity BEFORE token-budget truncation.
    blockers = [
        o["id"]
        for o in relevant
        if any("stop_target" in r for r in o["relevance_reasons"])
    ]
    omitted = 0
    if config.max_objects is not None:
        omitted = max(0, len(relevant) - config.max_objects)
        relevant = relevant[: config.max_objects]
    # Geometric coordinates/ranking are debug detail, not necessary LLM tokens.
    compact = [
        {
            k: v
            for k, v in o.items()
            if k not in ("position", "priority_group", "is_relevant")
        }
        for o in relevant
    ]
    mode = current["mode"].data if current["mode"] else {}
    gate = current["gate"].data if current["gate"] else {}
    active = (
        mode.get("mode") == 2
        and gate.get("data") == 0
        and mode.get("is_autoware_control_enabled") is True
        and mode.get("is_in_transition") is False
        if current["mode"] and current["gate"]
        else None
    )
    ego_history = [
        s for s in window.samples.get("ego", ()) if s.arrival_ns < window.end_ns
    ]
    flags = []
    for s in ego_history:
        x, y = finite(s.data.get("longitudinal_velocity")), finite(
            s.data.get("lateral_velocity")
        )
        flags.append(
            bool(np.hypot(x, y) <= config.stationary_speed_mps)
            if x is not None
            and y is not None
            and fresh(s, s.arrival_ns + 1, config.max_age_s)
            else None
        )
    wait, censored = (
        observed_run(ego_history, flags, config.max_age_s) if ego else (None, True)
    )
    blocker = (
        blockers[0]
        if active
        and ego_speed is not None
        and ego_speed <= config.stationary_speed_mps
        and len(blockers) == 1
        else None
    )
    quality = {}
    for alias in current:
        samples = [
            s for s in window.samples.get(alias, ()) if s.arrival_ns < window.end_ns
        ]
        last = samples[-1] if samples else None
        quality[alias] = {
            "sample_count": len(samples),
            "usable": current[alias] is not None,
            "freshness_basis": (
                "arrival"
                if alias in ("mode", "gate", "gear", "cruise", "avoidance")
                else "arrival_and_source"
            ),
            "observed_span_s": (
                (last.arrival_ns - samples[0].arrival_ns) / NS if last else None
            ),
            "last_arrival_age_s": (
                (window.end_ns - last.arrival_ns) / NS if last else None
            ),
            "last_source_age_s": (
                (window.end_ns - last.source_ns) / NS if last else None
            ),
        }
    payload = {
        "schema_version": "1.0",
        "window": {
            "start_ns": window.start_ns,
            "end_ns": window.end_ns,
            "interval": "[start, end)",
            "duration_s": (window.end_ns - window.start_ns) / NS,
            "history_duration_s": (window.end_ns - window.history_start_ns) / NS,
        },
        "route": {
            "direction": None,
            "number_of_total_lanes": None,
            "number_of_lanes_in_same_direction": None,
            "left_lane_available": None,
        },
        "left_lane": {
            "same_direction": None,
            "legal_for_ego": None,
            "clear_to_stop_line": None,
            "rear_gap_safe": None,
            "predicted_conflict": None,
        },
        "ego": {
            "speed_mps": ego_speed,
            "gear": (
                GEAR_NAMES.get(current["gear"].data.get("report"))
                if current["gear"]
                else None
            ),
        },
        "control": {
            "operation_mode": mode.get("mode"),
            "gate_mode": gate.get("data"),
            "autonomous_command_path_selected": active,
        },
        "objects": compact,
        "front_camera": {
            **window.camera_info,
            "status": (
                "stale"
                if window.camera_info.get("age_s") is not None
                and window.camera_info["age_s"] > config.max_age_s
                else window.camera_info.get("status", "not_loaded")
            ),
        },
        "traffic_signal": _signals(current["signals"]),
        "ego_waiting": {
            "time_waiting_in_seconds": wait,
            "duration_is_lower_bound": censored,
            "blocking_objekt": blocker,
            "candidate_blocking_objects": blockers,
            "basis": "low_speed_observation; blocker requires unique planner stop target and autonomous mode",
        },
        "data_quality": {
            "topics": quality,
            "reference_path_usable": corridor is not None,
            "ego_track_geometry_compatible": compatible,
            "missing_topics": window.missing_topics,
            "omitted_relevant_objects": omitted,
            "rejected_samples": window.rejected_samples,
        },
        "feature_definitions": {
            "distance_m": "ego reference point to object center, planar metres",
            "speed_mps": "nonnegative planar magnitude, not ego-relative",
            "blocks_ego_corridor": "footprint intersects finite reference corridor with configured half-width; not route blockage",
            "lane_and_route": "unknown without map/route association",
            "stationary_for_s": "observed duration, not inferred prehistory; disagreements are null",
        },
        "limitations": [
            "no_lanelet_route_association",
            "no_dynamic_collision_prediction",
            "position_only_marker_matching",
            "fresh_last_marker_batch_not_complete_rviz_state",
            "record_time_is_not_node_receive_time",
            "no_visual_activity_inference",
        ],
        "thresholds": asdict(config),
    }
    return FusionResult(
        json_safe(all_objects), json_safe(payload), json_safe(associations)
    )
