"""Bind saved periodic labels/model answers to a sample-time video overlay.

No model is loaded or called. Action events use decision_time_ns, not the original
generation wall clock. Existing strict evaluation results are never changed.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re

import pandas as pd

from llm_pipeline_old.prompting.loaders import ActionSetLoader
from llm_pipeline_old.validation import parse_output, schema_errors
from periodic_model_evaluation import load_model_evaluation
from periodic_sample_exploration import load_periodic_dataset
from scene_camera_video import OverlayEvent
from scenes.config import PipelineConfig
from scenes.types import SceneSource

MODEL_LABELS = {"gemma4_12b": "Gemma 4 12B", "qwen35_9b": "Qwen 3.5 9B"}


@dataclass(frozen=True)
class VideoAnnotations:
    """One explicitly selected series and its sample-time overlay events.

    Args: scene_id/series_key identify the saved series; events contain no future
        inference availability claim. trigger_ns is the recorded trigger start.
        source_recordings and source_sizes bind the alias to its original bags.
        rows is a diagnostic table for the chosen repeat only.
    """

    scene_id: str
    series_key: str
    events: tuple[OverlayEvent, ...]
    model_labels: dict[str, str]
    trigger_ns: int | None
    camera_topic: str
    source_recordings: tuple[Path, ...]
    source_sizes: dict[str, int]
    rows: pd.DataFrame
    warnings: tuple[str, ...]


def display_prediction(
    row: dict, response_schema: dict, allow_code_fence: bool
) -> tuple[str | None, str]:
    """Read the display action without altering the saved strict result.

    Args: row is one validated evaluation row; allow_code_fence enables removal
        of exactly one complete Markdown wrapper, explicitly for display only.
    Returns: Action and display status. Generation errors/incompatible inputs
        never become valid actions, even if their partial text resembles JSON.
    """
    status = row["output_status"]
    if status == "valid":
        return row["prediction"], "valid"
    if (
        status == "invalid"
        and allow_code_fence
        and isinstance(row.get("raw_text"), str)
    ):
        match = re.fullmatch(
            r"\s*```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```\s*", row["raw_text"], re.I
        )
        if match:
            parsed, errors = parse_output(match.group(1))
            if (
                parsed is not None
                and not errors
                and not schema_errors(parsed, response_schema)
            ):
                return parsed["action"], "format_wrapped"
    return None, status


def build_annotation_events(
    samples: pd.DataFrame,
    requests: pd.DataFrame,
    response_schema: dict,
    model_labels: dict[str, str],
    allow_code_fence: bool = True,
) -> tuple[OverlayEvent, ...]:
    """Build causal point-label events for exactly one selected series/repeat.

    Missing model replies create no replacement event, preserving the previous
    available answer. Present invalid/error replies explicitly clear its action.
    Ground truth is point-annotated and held until the next sample for display.
    """
    if samples["series_key"].nunique() > 1 or requests["repeat_index"].nunique() > 1:
        raise ValueError(
            "Select one series and one repeat before building video events"
        )
    if samples.duplicated("decision_time_ns").any():
        raise ValueError("Ambiguous simultaneous sample annotations")
    if requests.duplicated(["sample_key", "model"]).any():
        raise ValueError("Duplicate model answer for one video sample")
    indexed = samples.set_index("sample_key")
    events = []
    for row in samples.to_dict("records"):
        complete = row["ground_truth_status"] == "complete"
        events.append(
            OverlayEvent(
                int(row["decision_time_ns"]),
                "ground_truth",
                row["action"] if complete else None,
                "valid" if complete else "unknown",
                row["sample_id"],
            )
        )
    for row in requests.to_dict("records"):
        if row["model"] not in model_labels:
            continue
        if row["sample_key"] not in indexed.index:
            raise ValueError("Model response belongs to a different video sample")
        sample = indexed.loc[row["sample_key"]]
        if int(row["decision_time_ns"]) != int(sample["decision_time_ns"]):
            raise ValueError(
                "Model response and sample have different decision timestamps"
            )
        if row["output_status"] == "missing":
            continue
        action, status = display_prediction(row, response_schema, allow_code_fence)
        events.append(
            OverlayEvent(
                int(row["decision_time_ns"]),
                row["model"],
                action,
                status,
                row["sample_id"],
            )
        )
    return tuple(sorted(events, key=lambda event: (event.timestamp_ns, event.track)))


def load_video_annotations(
    dataset_root: Path,
    action_file: Path,
    scene_ids: list[str],
    *,
    export_id: str | None = None,
    experiment_id: str | None = None,
    repeat_index: int = 1,
    allow_code_fence: bool = True,
    series_keys: set[str] | None = None,
) -> dict[str, VideoAnnotations]:
    """Load current labels and saved model replies for explicit scene names.

    Args: dataset_root is the periodic profile; optional export/experiment IDs
        disambiguate historical copies. repeat_index is fixed across both models.
        series_keys optionally restricts file reads to relative export/scene keys;
        unrelated series are then excluded before their samples are opened.
    Returns: One bundle per alias, including no-sample/no-trigger scenes with
        explicit unknown overlays. Reads only; no bags, models or weights opened.
    Raises: ValueError for unknown/duplicate aliases, ambiguous series or repeats.
    """
    if not scene_ids or len(set(scene_ids)) != len(scene_ids):
        raise ValueError("Provide nonempty unique scene names")
    if type(repeat_index) is not int or repeat_index < 1:
        raise ValueError("repeat_index must be a positive integer")
    root = Path(dataset_root).expanduser().resolve()
    tables = load_periodic_dataset(
        root, action_file, read_object_plots=False, series_keys=series_keys
    )
    series = tables["series"]
    if export_id is not None:
        series = series.loc[series["export_id"].eq(export_id)]
    selected = {}
    for alias in scene_ids:
        matches = series.loc[series["scene_id"].eq(alias)]
        if len(matches) != 1:
            raise ValueError(
                f"Expected one saved series for {alias!r}; choose export_id explicitly"
            )
        selected[alias] = matches.iloc[0]
    keys = {record["series_key"] for record in selected.values()}
    samples = tables["samples"]
    samples = (
        samples.loc[samples["series_key"].isin(keys)].copy()
        if not samples.empty
        else samples.copy()
    )
    requests = pd.DataFrame()
    if not samples.empty:
        evaluation = load_model_evaluation(
            samples, action_file, experiment_id=experiment_id
        )
        requests = evaluation["requests"]
        if repeat_index not in requests["repeat_index"].unique():
            raise ValueError(
                f"Repeat {repeat_index} not available in the selected experiment"
            )
        requests = requests.loc[requests["repeat_index"].eq(repeat_index)].copy()
    schema = (
        ActionSetLoader(Path(action_file).parent)
        .load(Path(action_file).stem)
        .document["response_schema"]
    )
    bundles = {}
    for alias, record in selected.items():
        series_dir = Path(record["series_dir"])
        document = json.loads((series_dir / "series.json").read_text(encoding="utf-8"))
        scene_samples = (
            samples.loc[samples["series_key"].eq(record["series_key"])].copy()
            if not samples.empty
            else samples.copy()
        )
        scene_requests = (
            requests.loc[requests["series_key"].eq(record["series_key"])].copy()
            if not requests.empty
            else requests.copy()
        )
        warnings = []
        origin = document.get("origin", {})
        trigger = origin.get("trigger_start_ns")
        trigger_ns = int(trigger) if trigger is not None else None
        paths = tuple(
            Path(path).expanduser().resolve()
            for path in document.get("source_recordings", [])
        )
        sizes = {}
        topic = PipelineConfig().camera_topic
        if scene_samples.empty:
            events = ()
            warnings.append(
                "No saved samples/labels/model responses; no trigger is invented."
            )
        else:
            manifest = json.loads(
                (Path(scene_samples.iloc[0]["sample_dir"]) / "manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            topic = (
                manifest.get("camera", {}).get("topic")
                or manifest.get("config", {}).get("camera_topic")
                or topic
            )
            sizes = {
                str(Path(source["path"]).resolve()): int(source["size_bytes"])
                for source in manifest["source_recordings"]
                if source.get("size_bytes") is not None
            }
            events = build_annotation_events(
                scene_samples, scene_requests, schema, MODEL_LABELS, allow_code_fence
            )
            if allow_code_fence:
                warnings.append(
                    "Complete JSON code fences may be unwrapped for display (*); strict evaluations stay unchanged."
                )
            if trigger_ns is None:
                warnings.append(
                    "Trigger start is unknown; no activation time is invented."
                )
        bundles[alias] = VideoAnnotations(
            alias,
            record["series_key"],
            events,
            dict(MODEL_LABELS),
            trigger_ns,
            topic,
            paths,
            sizes,
            scene_requests,
            tuple(warnings),
        )
    return bundles


def validate_recording_source(
    source: SceneSource, annotations: VideoAnnotations
) -> None:
    """Require the configured alias to resolve to the annotated source recordings.

    File sizes are checked when recorded; paths alone cannot prove full byte
    identity. No multi-gigabyte bag hashes are silently calculated.
    """
    actual = {path.resolve() for path in source.paths}
    if actual != set(annotations.source_recordings):
        raise ValueError(
            "Scene configuration resolves to different recordings than the saved annotations"
        )
    for path in actual:
        expected = annotations.source_sizes.get(str(path))
        if expected is not None and path.stat().st_size != expected:
            raise ValueError(f"Recording size changed since annotation export: {path}")
