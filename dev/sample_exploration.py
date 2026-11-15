"""Read-only tables for exploring saved scene-profile samples.

The JSON export contains selected objects only. ``scene_all.html`` provides
current drawable object centres, not every raw detection or every past track.
Geometric zone flags describe centres; they do not reproduce class-dependent
selection, bounding-box overlap, prediction checks, or a ground-truth relevance.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import pandas as pd
from PIL import Image


SCALAR_FIELDS = (
    "route.direction",
    "route.number_of_total_lanes",
    "route.number_of_lanes_in_same_direction",
    "route.left_lane_available",
    "left_lane.same_direction",
    "left_lane.legal_for_ego",
    "left_lane.clear_to_stop_line",
    "left_lane.rear_gap_safe",
    "left_lane.predicted_conflict",
    "traffic_signal.state",
    "traffic_signal.distance_to_stop_line_m",
    "intersection.present",
    "intersection.distance_m",
)
OBJECT_FIELDS = ("lane", "predicted_conflict")


def natural_key(value: object) -> tuple:
    """Return a numeric-aware sort key for scene names or paths."""
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", str(value))
    )


def _read_json(path: Path) -> dict:
    """Read one JSON object; fail with its source path on malformed input."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"Cannot read JSON: {path}") from error
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value


def _plot_objects(path: Path) -> list[dict]:
    """Decode current finite centres from Plotly JSON without executing HTML.

    Only single-point ``markers+text`` traces are object observations. Duplicate
    labels and malformed traces fail rather than silently distorting counts.
    """
    text = path.read_text(encoding="utf-8")
    marker = "Plotly.newPlot("
    if marker not in text:
        raise ValueError(f"No Plotly.newPlot call in {path}")
    remaining = text[text.rindex(marker) + len(marker) :].lstrip()
    decoder = json.JSONDecoder()
    try:
        _, end = decoder.raw_decode(remaining)
        remaining = remaining[end:].lstrip()
        if not remaining.startswith(","):
            raise ValueError("Missing argument separator")
        traces, _ = decoder.raw_decode(remaining[1:].lstrip())
    except ValueError as error:
        raise ValueError(f"Cannot decode Plotly trace JSON: {path}") from error
    if not isinstance(traces, list):
        raise ValueError(f"Expected a list of Plotly traces: {path}")
    observations, seen = [], set()
    for trace in traces:
        if trace.get("mode") != "markers+text":
            continue
        # Planner references can also use markers+text, but have no object
        # relevance hover text. They must not enter object counts.
        if not isinstance(trace.get("hovertext"), str):
            continue
        x, y, labels = trace.get("x"), trace.get("y"), trace.get("text")
        if not all(isinstance(values, list) and len(values) == 1 for values in (x, y, labels)):
            raise ValueError(f"Unexpected object marker format: {path}")
        label = str(labels[0])
        if label in seen:
            raise ValueError(f"Duplicate current object label {label!r}: {path}")
        seen.add(label)
        if x[0] is None or y[0] is None:
            continue
        forward, left = float(x[0]), float(y[0])
        if not math.isfinite(forward) or not math.isfinite(left):
            continue
        observations.append(
            {
                "object_id": label,
                "forward_m": forward,
                "left_m": left,
                "distance_m": math.hypot(forward, left),
                "hover_reasons": tuple(
                    reason.strip() for reason in trace["hovertext"].split(",") if reason.strip()
                ),
            }
        )
    return observations


def _object_rows(sample_dir: Path, scene: dict, manifest: dict, identity: dict) -> list[dict]:
    """Match drawable centres to selected JSON objects and attach zone features."""
    selected = {obj["id"]: obj for obj in scene["objects"]}
    if len(selected) != len(scene["objects"]):
        raise ValueError(f"Duplicate selected object IDs: {sample_dir}")
    settings = manifest["config"]["analysis"]
    observations = _plot_objects(sample_dir / "scene_all.html")
    seen_selected = set()
    rows = []
    for observation in observations:
        object_id = observation["object_id"]
        obj = selected.get(object_id)
        if obj is not None:
            expected = obj["relative_position_m"]
            if not all(
                math.isclose(observation[axis], expected[key], abs_tol=1e-6)
                for axis, key in (("forward_m", "forward"), ("left_m", "left"))
            ):
                raise ValueError(f"JSON/plot position mismatch for {object_id}: {sample_dir}")
            if not math.isclose(observation["distance_m"], obj["distance_m"], abs_tol=1e-6):
                raise ValueError(f"JSON/plot distance mismatch for {object_id}: {sample_dir}")
            seen_selected.add(object_id)
        angle = abs(math.degrees(math.atan2(observation["left_m"], observation["forward_m"])))
        sector = observation["distance_m"] <= settings["radius_m"] and angle <= settings["opening_angle_deg"] / 2
        nearby = observation["distance_m"] <= settings["maneuver_context_radius_m"]
        zone = {(True, True): "sector + nearby", (True, False): "sector only",
                (False, True): "nearby only", (False, False): "outside both"}[(sector, nearby)]
        rows.append(
            {
                **identity, **observation,
                "selected": obj is not None,
                "status": "relevant" if obj is not None else "not_selected",
                "class": obj["class"] if obj is not None else "unknown",
                "speed_mps": obj.get("speed_mps") if obj is not None else None,
                "blocks_ego_corridor": obj.get("blocks_ego_corridor") if obj is not None else None,
                "reasons": tuple(obj["relevance"]["reasons"]) if obj is not None else (),
                "invalid_geometry": "invalid_geometry" in observation["hover_reasons"],
                "inside_sector": sector,
                "inside_nearby": nearby,
                "zone_combination": zone,
                "track_id": manifest.get("object_id_map", {}).get(object_id),
                "stationary_for_s": obj.get("stationary_for_s") if obj is not None else None,
                "stationary_duration_is_lower_bound": obj.get("stationary_duration_is_lower_bound") if obj is not None else None,
            }
        )
    if seen_selected != set(selected):
        raise ValueError(f"Selected objects missing from current plot: {set(selected) - seen_selected}: {sample_dir}")
    return rows


def _missingness_rows(scene: dict, identity: dict) -> list[dict]:
    """Return per-sample missing fractions, preserving false/zero as known.

    Scalars have one value. Object fields use selected JSON objects only;
    an empty object set has n_values=0 and missing_fraction=NaN, not 100%.
    """
    rows = []
    for field in SCALAR_FIELDS:
        group, name = field.split(".")
        absent = scene.get(group, {}).get(name) is None
        rows.append({**identity, "field": field, "missing": absent, "missing_fraction": float(absent), "n_values": 1})
    for field in OBJECT_FIELDS:
        values = [obj.get(field) for obj in scene["objects"]]
        fraction = sum(value is None for value in values) / len(values) if values else float("nan")
        rows.append({**identity, "field": f"objects.{field}", "missing": fraction == 1.0, "missing_fraction": fraction, "n_values": len(values)})
    return rows


def _image_info(sample_dir: Path, camera: dict) -> dict:
    """Read optional camera dimensions/hash; available-but-absent images fail."""
    path = sample_dir / "camera.jpg"
    if not path.exists():
        if camera.get("status") == "available":
            raise ValueError(f"Camera status available but image absent: {path}")
        return {"image_width": None, "image_height": None, "image_sha256": None}
    with Image.open(path) as image:
        width, height = image.size
    return {"image_width": width, "image_height": height, "image_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def _sample_row(data: dict, manifest: dict, sample_dir: Path, identity: dict, objects: list[dict]) -> dict:
    """Summarize one sample without assigning a semantic quality score."""
    scene, camera, quality = data["scene"], data["camera"], data["quality"]
    selected = scene["objects"]
    lower_bound = sum(obj.get("stationary_duration_is_lower_bound") is True for obj in selected)
    return {
        **identity, "sample_dir": str(sample_dir.resolve()),
        "n_relevant": len(selected), "n_all_plot": len(objects),
        "n_not_selected_plot": sum(not obj["selected"] for obj in objects),
        "n_filtered": sum(not obj["selected"] and not obj["invalid_geometry"] for obj in objects),
        "n_uncertain_plot": sum(obj["invalid_geometry"] for obj in objects),
        "n_uncertain": quality["excluded_uncertain_count"],
        "camera_age_ms": None if camera.get("age_s") is None else 1000 * camera["age_s"],
        "camera_status": camera.get("status"), "trigger_group": manifest.get("trigger_group"),
        "geometry_available": quality["geometry_available"],
        "map_available": scene["analysis"]["map_available"],
        "scene_json_chars": len(json.dumps(scene, ensure_ascii=False, separators=(",", ":"))),
        "object_json_chars": len(json.dumps(selected, ensure_ascii=False, separators=(",", ":"))),
        "stationary_lower_bound_fraction": lower_bound / len(selected) if selected else float("nan"),
        "sector_radius_m": manifest["config"]["analysis"]["radius_m"],
        "sector_angle_deg": manifest["config"]["analysis"]["opening_angle_deg"],
        "nearby_radius_m": manifest["config"]["analysis"]["maneuver_context_radius_m"],
        "corridor_half_width_m": manifest["config"]["analysis"]["corridor_half_width_m"],
        "analysis_horizon_s": manifest["config"]["analysis"]["horizon_s"],
        **_image_info(sample_dir, camera),
    }


def load_dataset(dataset_root: Path) -> dict[str, pd.DataFrame]:
    """Load selected facts, drawable objects, missingness and provenance tables.

    Args: dataset_root contains training/test saved sample directories.
    Returns: DataFrames samples, objects, missingness, channel_ages, sources,
        reasons. Channel age uses receipt time; camera age uses source time.
        ``n_filtered`` excludes drawable invalid geometry; ``n_uncertain`` is
        the manifest count and can include objects absent from the plot.
    Raises: ValueError/FileNotFoundError for incomplete or inconsistent exports.
        No input or output file is changed.
    """
    dataset_root = Path(dataset_root)
    tables = {key: [] for key in ("samples", "objects", "missingness", "channel_ages", "sources", "reasons")}
    for split in ("training", "test"):
        split_root = dataset_root / split
        paths = sorted(
            (path for path in split_root.rglob("sample_data.json")
             if "llm_runs" not in path.relative_to(split_root).parts),
            key=natural_key,
        )
        if not paths:
            raise ValueError(f"No samples found in {dataset_root / split}")
        seen = set()
        for path in paths:
            data, manifest = _read_json(path), _read_json(path.parent / "manifest.json")
            sample_id = manifest["sample_id"]
            if sample_id in seen:
                raise ValueError(f"Repeated sample ID in {split}: {sample_id}; choose one run")
            seen.add(sample_id)
            identity = {"split": split, "scene_id": manifest["scene_id"], "sample_id": sample_id}
            objects = _object_rows(path.parent, data["scene"], manifest, identity)
            tables["samples"].append(_sample_row(data, manifest, path.parent, identity, objects))
            tables["objects"].extend(objects)
            tables["missingness"].extend(_missingness_rows(data["scene"], identity))
            tables["channel_ages"].extend({**identity, "channel": channel, "age_ms": age * 1000} for channel, age in manifest.get("channel_ages_s", {}).items())
            tables["sources"].extend({**identity, "source_path": source["path"]} for source in manifest["source_recordings"])
            tables["reasons"].extend({**identity, "object_id": obj["object_id"], "reason": reason} for obj in objects if obj["selected"] for reason in obj["reasons"])
    result = {key: pd.DataFrame(rows) for key, rows in tables.items()}
    # Counts must partition drawable centres, never mix the full uncertainty count.
    sample_table = result["samples"]
    if not (sample_table.n_all_plot == sample_table.n_relevant + sample_table.n_filtered + sample_table.n_uncertain_plot).all():
        raise ValueError("Drawable object counts do not form a disjoint partition")
    return result
