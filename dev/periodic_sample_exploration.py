"""Read-only exploration tables for timestamp-grid sample exports and labels.

Only sample-local ground truth is evaluated. Model-run snapshots and annotation
history are excluded. Existing MVP helpers retain the same drawable-object and
missingness semantics; no labels or independence claims are inferred from rules.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import pandas as pd
import yaml

import sample_exploration as base
from llm_pipeline_old.prompting.loaders import ActionSetLoader
from llm_pipeline_old.sample_loader import SampleLoader, discover_samples
from llm_pipeline_old.types import PreparedPrompt
from llm_pipeline_old.validation import ground_truth_status, load_ground_truth

IDENTITY = ["export_id", "series_key", "scene_id", "sample_id", "sample_key"]
OBJECT_COLUMNS = IDENTITY + [
    "object_id",
    "forward_m",
    "left_m",
    "distance_m",
    "hover_reasons",
    "selected",
    "status",
    "class",
    "speed_mps",
    "blocks_ego_corridor",
    "reasons",
    "invalid_geometry",
    "inside_sector",
    "inside_nearby",
    "zone_combination",
    "track_id",
    "stationary_for_s",
    "stationary_duration_is_lower_bound",
]


def _integer(value: object, field: str) -> int:
    """Read an exact integer without conversion through floating-point seconds.

    Args: value is an integer or its decimal string; field identifies errors.
    Returns: Python integer. Raises: ValueError for booleans/floats/nonintegers.
    """
    if isinstance(value, bool) or not re.fullmatch(r"-?[0-9]+", str(value)):
        raise ValueError(f"Expected integer {field}, got {value!r}")
    return int(value)


def _optional_integer(value: object, field: str) -> int | None:
    """Preserve absent series times as unknown; otherwise read exact nanoseconds."""
    return None if value is None else _integer(value, field)


def _file_sha256(path: Path) -> str | None:
    """Hash existing file bytes for later read-only validation, else return None."""
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def _annotation(sample_dir: Path, sample_id: str, action_set) -> dict:
    """Validate one manual action with the existing versioned annotation contract.

    Args: sample_dir is a completed sample; sample_id and action_set bind identity.
    Returns: Status, diagnostics, raw action, and action only when fully complete.
        Malformed YAML/mappings become invalid rows; filesystem errors propagate.
    """
    path = sample_dir / "ground_truth.yaml"
    prompt = PreparedPrompt(
        sample_id,
        "exploration",
        "",
        None,
        action_set.document["response_schema"],
        {"action_set": action_set.reference},
    )
    document = None
    try:
        document = load_ground_truth(path)
        status, errors = ground_truth_status(document, prompt)
    except (ValueError, yaml.YAMLError) as error:
        status, errors = "invalid", [str(error)]
    expected = document.get("expected") if document is not None else None
    raw_action = expected.get("action") if isinstance(expected, dict) else None
    description = document.get("description") if document is not None else None
    return {
        "label_path": str(path),
        "ground_truth_status": status,
        "raw_action": raw_action,
        "action": raw_action if status == "complete" else None,
        "label_description": description if isinstance(description, str) else None,
        "label_errors": tuple(errors),
        "label_sha256": _file_sha256(path),
    }


def _selected_objects(scene: dict, manifest: dict, identity: dict) -> list[dict]:
    """Read selected JSON objects when plot loading is explicitly disabled.

    Drawable/excluded counts and geometric zone flags remain unknown in this mode.
    JSON object distances, reference-frame coordinates and reasons are preserved.
    """
    rows = []
    for obj in scene["objects"]:
        rows.append(
            {
                **identity,
                "object_id": obj["id"],
                "forward_m": obj["relative_position_m"]["forward"],
                "left_m": obj["relative_position_m"]["left"],
                "distance_m": obj["distance_m"],
                "hover_reasons": (),
                "selected": True,
                "status": "relevant",
                "class": obj["class"],
                "speed_mps": obj.get("speed_mps"),
                "blocks_ego_corridor": obj.get("blocks_ego_corridor"),
                "reasons": tuple(obj["relevance"]["reasons"]),
                "invalid_geometry": None,
                "inside_sector": None,
                "inside_nearby": None,
                "zone_combination": None,
                "track_id": manifest.get("object_id_map", {}).get(obj["id"]),
                "stationary_for_s": obj.get("stationary_for_s"),
                "stationary_duration_is_lower_bound": obj.get(
                    "stationary_duration_is_lower_bound"
                ),
            }
        )
    return rows


def _series_inventory(
    root: Path, series_keys: set[str] | None = None
) -> list[tuple[Path, dict, dict]]:
    """Read all series, including no-trigger scenes, with unrounded time metadata.

    Returns: Triples of directory, original document and summary row.
    Raises: ValueError for absent series, invalid intervals or duplicate sample IDs.
    """
    paths = sorted(
        (
            p
            for p in root.rglob("series.json")
            if not {"llm_runs", "ground_truth_history"}.intersection(
                p.relative_to(root).parts
            )
        ),
        key=base.natural_key,
    )
    if series_keys is not None:
        paths = [
            p for p in paths if p.parent.relative_to(root).as_posix() in series_keys
        ]
        found = {p.parent.relative_to(root).as_posix() for p in paths}
        if found != series_keys:
            raise ValueError(f"Unknown series keys: {sorted(series_keys - found)}")
    if not paths:
        raise ValueError(f"No periodic series.json found in {root}")
    result = []
    for path in paths:
        doc = base._read_json(path)
        interval = _integer(doc["interval_ns"], f"interval_ns in {path}")
        if interval <= 0:
            raise ValueError(f"Nonpositive interval_ns in {path}")
        listed = doc["samples"]
        if len({sample["sample_id"] for sample in listed}) != len(listed):
            raise ValueError(f"Duplicate listed sample IDs in {path}")
        origin = doc.get("origin", {})
        row = {
            "export_id": path.parent.parent.relative_to(root).as_posix(),
            "series_key": path.parent.relative_to(root).as_posix(),
            "series_dir": str(path.parent),
            "scene_id": doc["scene_id"],
            "status": doc.get("status"),
            "n_listed_samples": len(listed),
            "n_skipped": len(doc.get("skipped", [])),
            "interval_ns": interval,
            "anchor_time_ns": _optional_integer(
                origin.get("anchor_time_ns"), "anchor_time_ns"
            ),
            "selected_stream_start_ns": _optional_integer(
                doc.get("selected_stream_start_ns"), "selected_stream_start_ns"
            ),
            "selected_stream_end_ns": _optional_integer(
                doc.get("selected_stream_end_ns"), "selected_stream_end_ns"
            ),
            "sampling_end_ns": _optional_integer(
                doc.get("sampling_end_ns"), "sampling_end_ns"
            ),
            "origin_trigger_group": origin.get("trigger_group"),
            "series_sha256": _file_sha256(path),
        }
        result.append((path.parent, doc, row))
    return result


def load_periodic_dataset(
    dataset_root: Path,
    action_file: Path,
    *,
    read_object_plots: bool = True,
    series_keys: set[str] | None = None,
) -> dict[str, pd.DataFrame]:
    """Read saved periodic samples, validated labels and per-series provenance.

    Args:
        dataset_root: Export/scene/sample root; series.json defines membership.
        action_file: Versioned action YAML used by the existing label validator.
        read_object_plots: Read current drawable centres from scene_all.html.
            False retains selected JSON objects only and sets plot counts to NaN.
        series_keys: Optional export/scene directory keys relative to dataset_root.
            Restricts reads and membership checks to those series, isolating
            unrelated damaged exports. None validates the entire dataset.
    Returns:
        Tables samples, series, objects, missingness, channel_ages, sources, reasons.
        Sample keys include export/scene/sample, allowing repeated IDs in separate
        exports without pretending they are distinct independent driving events.
        Absolute nanoseconds are integers, never floats. No source is changed.
    Raises:
        ValueError for inconsistent completed sample/series identity or timestamps.
        File/JSON/plot errors propagate; malformed labels remain diagnostic rows.
    """
    root = Path(dataset_root).expanduser().resolve()
    action_path = Path(action_file).expanduser().resolve()
    action_set = ActionSetLoader(action_path.parent).load(action_path.stem)
    inventory = _series_inventory(root, series_keys)
    discovery_roots = (
        [directory for directory, _, _ in inventory]
        if series_keys is not None
        else [root]
    )
    try:
        discovered = set(discover_samples(discovery_roots))
    except ValueError:
        if any(document["samples"] for _, document, _ in inventory):
            raise
        # A selected no-trigger series legitimately contains no completed samples.
        discovered = set()
    indexed = set()
    tables = {
        name: []
        for name in (
            "samples",
            "series",
            "objects",
            "missingness",
            "channel_ages",
            "sources",
            "reasons",
        )
    }
    loader = SampleLoader()
    for directory, series_doc, series_row in inventory:
        actual = {p for p in discovered if p.parent == directory}
        listed = {
            (directory / entry["directory"]).resolve()
            for entry in series_doc["samples"]
        }
        if actual != listed:
            raise ValueError(
                f"Series/sample membership mismatch in {directory}: "
                f"{len(actual)} discovered, {len(listed)} listed"
            )
        series_row["n_samples"] = len(actual)
        tables["series"].append(series_row)
        for entry in sorted(
            series_doc["samples"],
            key=lambda s: _integer(s["timestamp_ns"], "timestamp_ns"),
        ):
            sample_dir = (directory / entry["directory"]).resolve()
            if sample_dir.parent != directory:
                raise ValueError(f"Sample directory leaves series: {sample_dir}")
            loaded = loader.load(sample_dir)
            manifest, data = loaded.manifest, loaded.data.to_dict()
            scene = data["scene"]
            timestamp = _integer(scene["decision_time_ns"], "decision_time_ns")
            if (
                loaded.sample_id != entry["sample_id"]
                or manifest["scene_id"] != series_doc["scene_id"]
                or timestamp != _integer(entry["timestamp_ns"], "timestamp_ns")
            ):
                raise ValueError(f"Series identity/timestamp mismatch: {sample_dir}")
            identity = {
                key: series_row[key] for key in ("export_id", "series_key", "scene_id")
            }
            identity.update(
                sample_id=loaded.sample_id,
                sample_key=sample_dir.relative_to(root).as_posix(),
            )
            objects = (
                base._object_rows(sample_dir, scene, manifest, identity)
                if read_object_plots
                else _selected_objects(scene, manifest, identity)
            )
            sample = base._sample_row(
                data,
                manifest,
                sample_dir,
                identity,
                objects if read_object_plots else [],
            )
            if not read_object_plots:
                for name in (
                    "n_all_plot",
                    "n_not_selected_plot",
                    "n_filtered",
                    "n_uncertain_plot",
                ):
                    sample[name] = float("nan")
            anchor, start = (
                series_row["anchor_time_ns"],
                series_row["selected_stream_start_ns"],
            )
            source_paths = sorted(
                {source["path"] for source in manifest["source_recordings"]}
            )
            sample.update(
                decision_time_ns=timestamp,
                sample_index=_integer(entry["sample_index"], "sample_index"),
                interval_ns=series_row["interval_ns"],
                offset_s=None if anchor is None else (timestamp - anchor) / 1e9,
                recording_offset_s=None if start is None else (timestamp - start) / 1e9,
                ego_speed_mps=scene["ego"].get("speed_mps"),
                origin_trigger_group=series_row["origin_trigger_group"],
                sampling_mode=manifest.get("sampling_mode"),
                source_fingerprint=hashlib.sha256(
                    json.dumps(source_paths, separators=(",", ":")).encode()
                ).hexdigest(),
                scene_sha256=_file_sha256(sample_dir / "scene.json"),
                manifest_sha256=_file_sha256(sample_dir / "manifest.json"),
                sample_data_sha256=_file_sha256(sample_dir / "sample_data.json"),
                **_annotation(sample_dir, loaded.sample_id, action_set),
            )
            tables["samples"].append(sample)
            tables["objects"].extend(objects)
            tables["missingness"].extend(base._missingness_rows(scene, identity))
            tables["channel_ages"].extend(
                {**identity, "channel": channel, "age_ms": age * 1000}
                for channel, age in manifest.get("channel_ages_s", {}).items()
            )
            tables["sources"].extend(
                {**identity, "source_path": path} for path in source_paths
            )
            tables["reasons"].extend(
                {**identity, "object_id": obj["object_id"], "reason": reason}
                for obj in objects
                if obj["selected"]
                for reason in obj["reasons"]
            )
            indexed.add(sample_dir)
    if indexed != discovered:
        raise ValueError(
            f"Completed samples without a matching series: {discovered - indexed}"
        )
    columns = {
        "objects": OBJECT_COLUMNS,
        "missingness": IDENTITY + ["field", "missing", "missing_fraction", "n_values"],
        "channel_ages": IDENTITY + ["channel", "age_ms"],
        "sources": IDENTITY + ["source_path"],
        "reasons": IDENTITY + ["object_id", "reason"],
    }
    result = {
        name: pd.DataFrame(rows, columns=columns.get(name))
        for name, rows in tables.items()
    }
    for name in (
        "anchor_time_ns",
        "selected_stream_start_ns",
        "selected_stream_end_ns",
        "sampling_end_ns",
    ):
        # Build directly from Python integers to avoid pandas' float inference
        # when no-trigger scenes mix unknown values with nanosecond timestamps.
        result["series"][name] = pd.array(
            [row[name] for row in tables["series"]], dtype="Int64"
        )
    if read_object_plots and not result["samples"].empty:
        sample = result["samples"]
        if not (
            sample.n_all_plot
            == sample.n_relevant + sample.n_filtered + sample.n_uncertain_plot
        ).all():
            raise ValueError("Drawable object counts do not form a disjoint partition")
    return result


def adjacent_label_pairs(samples: pd.DataFrame) -> pd.DataFrame:
    """Return observed adjacent valid labels on one exact per-series sample grid.

    Args: samples is a load_periodic_dataset sample table, possibly reordered.
    Returns: Current rows plus previous_action, previous_sample_id, delta_s and
        is_change. Missing/invalid labels, absent grid slots, duplicate timestamps
        and series boundaries cannot be bridged. Times are subtracted as integers.
    """
    extra = ["previous_action", "previous_sample_id", "delta_s", "is_change"]
    rows = []
    for _, group in samples.groupby("series_key", sort=False):
        ordered = group.sort_values(["decision_time_ns", "sample_id"], kind="stable")
        previous = None
        duplicate_times = set(
            ordered.loc[
                ordered.duplicated("decision_time_ns", keep=False), "decision_time_ns"
            ]
        )
        for current in ordered.to_dict("records"):
            if previous is not None:
                delta = int(current["decision_time_ns"]) - int(
                    previous["decision_time_ns"]
                )
                interval = int(current["interval_ns"])
                valid = (
                    current["ground_truth_status"]
                    == previous["ground_truth_status"]
                    == "complete"
                    and current["action"] is not None
                    and previous["action"] is not None
                    and interval > 0
                    and delta == interval == int(previous["interval_ns"])
                    and current["decision_time_ns"] not in duplicate_times
                    and previous["decision_time_ns"] not in duplicate_times
                )
                if valid:
                    rows.append(
                        {
                            **current,
                            "previous_action": previous["action"],
                            "previous_sample_id": previous["sample_id"],
                            "delta_s": delta / 1e9,
                            "is_change": current["action"] != previous["action"],
                        }
                    )
            previous = current
    return pd.DataFrame(rows, columns=list(samples.columns) + extra)
