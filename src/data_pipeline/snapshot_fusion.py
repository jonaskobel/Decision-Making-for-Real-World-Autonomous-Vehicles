"""Additive MCAP -> five-second window -> fusion -> JSON/RGB export.

Uses existing ROS2, scene loader, topic extractors and camera decoder unchanged.
Only the final compressed front image is pixel-decoded; no video/ML model needed.
"""

from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
import json
import math
import os
from mcap.reader import make_reader

from .ros import ROS2
from .timeframe import TimeFrame
from .feature_extraction import build_extractors, EXTRACTORS
from .feature_extraction.extractor import resolve_timestamp
from .fusion import (
    TOPICS,
    MARKER_ROLES,
    Sample,
    SnapshotWindow,
    FusionConfig,
    FusionResult,
    fuse_snapshot,
    json_safe,
    NS,
)


def seconds_ns(value, name, *, zero=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    value = float(value)
    if not math.isfinite(value) or value < 0 or (not zero and value == 0):
        raise ValueError(f"{name} must be {'nonnegative' if zero else 'positive'}")
    ns = round(value * NS)
    if not zero and ns == 0:
        raise ValueError(f"{name} is below timestamp precision")
    return ns


def normalize_paths(paths):
    paths = (paths,) if isinstance(paths, (str, bytes, os.PathLike)) else tuple(paths)
    if not paths:
        raise ValueError("At least one MCAP path is required")
    normalized = tuple(Path(p).expanduser().resolve() for p in paths)
    if len(set(normalized)) != len(normalized):
        raise ValueError("Duplicate MCAP paths would double-count measurements")
    return normalized


def bag_inventory(paths):
    available = set()
    starts = []
    ends = []
    for path in normalize_paths(paths):
        with path.open("rb") as stream:
            summary = make_reader(stream).get_summary()
            if summary is None or summary.statistics is None:
                raise ValueError(f"Indexed MCAP summary required: {path}")
            available.update(c.topic for c in summary.channels.values())
            if summary.statistics.message_count:
                starts.append(summary.statistics.message_start_time)
                ends.append(summary.statistics.message_end_time)
    if not starts:
        raise ValueError("All bags are empty")
    return available, min(starts), max(ends)


def resolve_window(
    paths, *, end_time=None, snapshot_s=None, duration_s=5.0, history_s=0.0
):
    """End timestamp OR seconds after earliest bag log time; [end-duration, end)."""
    if (end_time is None) == (snapshot_s is None):
        raise ValueError("Supply exactly one of end_time or snapshot_s")
    duration_ns = seconds_ns(duration_s, "duration_s")
    history_ns = seconds_ns(history_s, "history_s", zero=True)
    if snapshot_s is not None:
        _, origin, _ = bag_inventory(paths)
        end_ns = origin + seconds_ns(snapshot_s, "snapshot_s", zero=True)
    else:
        if isinstance(end_time, bool):
            raise ValueError("end_time cannot be bool")
        end_ns = TimeFrame(start_ns=end_time).start
    start_ns = end_ns - duration_ns
    if start_ns < 0:
        raise ValueError("Window starts before epoch")
    return start_ns, end_ns, max(0, start_ns - history_ns)


class _Recorder:
    def __init__(self, processor, *, markers=False, camera_start=None, end_ns=None):
        self.processor = processor
        self.arrivals = []
        self.markers = markers
        self.camera_start = camera_start
        self.end_ns = end_ns
        self.rejected = 0

    def process_record(self, message, timestamp_ns):
        if self.camera_start is not None:
            stamp, _ = resolve_timestamp(message, timestamp_ns)
            # Do not return an image from the optional prehistory or future.
            if (
                not self.camera_start <= timestamp_ns < self.end_ns
                or not self.camera_start <= stamp < self.end_ns
            ):
                self.rejected += 1
                return
        if self.markers:
            message = SimpleNamespace(
                markers=[
                    m
                    for m in message.markers
                    if m.action == 3
                    or m.ns in MARKER_ROLES
                    or m.ns.endswith("_info_reason")
                ]
            )
        self.processor.process_record(message, timestamp_ns)
        self.arrivals.append(int(timestamp_ns))

    def finalize(self):
        return self.processor.finalize()


def load_snapshot(
    paths,
    *,
    end_time=None,
    snapshot_s=None,
    duration_s=5.0,
    history_s=0.0,
    include_camera=True,
) -> SnapshotWindow:
    paths = normalize_paths(paths)
    start, end, history_start = resolve_window(
        paths,
        end_time=end_time,
        snapshot_s=snapshot_s,
        duration_s=duration_s,
        history_s=history_s,
    )
    available, _, _ = bag_inventory(paths)
    aliases = [
        a
        for a, t in TOPICS.items()
        if t in available and (a != "camera" or include_camera)
    ]
    base = build_extractors([TOPICS[a] for a in aliases if a != "camera"])
    if "camera" in aliases:
        topic = TOPICS["camera"]
        base[topic] = (topic, EXTRACTORS[topic](last_n_picture=1))
    wrappers = {}
    for alias in aliases:
        processor = base[TOPICS[alias]][1]
        wrappers[alias] = _Recorder(
            processor,
            markers=alias in ("cruise", "avoidance"),
            camera_start=start if alias == "camera" else None,
            end_ns=end,
        )
    try:
        results = ROS2().ros_bag_extract(
            paths,
            {TOPICS[a]: (TOPICS[a], w) for a, w in wrappers.items()},
            start_ns=history_start,
            end_ns=end,
        )
    finally:
        # picture mode has no file handles, but close on decoding/reader failures.
        for w in wrappers.values():
            close = getattr(w.processor, "close", None)
            if close is not None:
                close()
    window = SnapshotWindow(
        start,
        end,
        history_start,
        missing_topics=[
            t
            for a, t in TOPICS.items()
            if t not in available and (a != "camera" or include_camera)
        ],
    )
    for alias, wrapper in wrappers.items():
        result = results[TOPICS[alias]]
        window.rejected_samples[alias] = wrapper.rejected
        if alias == "camera":
            if result.pictures:
                window.camera_rgb = result.pictures[-1]
                stamp = int(result.picture_timestamps_ns[-1])
                window.camera_info = {
                    "topic": TOPICS[alias],
                    "source_ns": stamp,
                    "arrival_ns": wrapper.arrivals[-1],
                    "age_s": (end - stamp) / NS,
                    "color_space": "RGB",
                    "status": "available",
                }
            continue
        numeric = {k: series.values() for k, series in result.numeric.items()}
        window.samples[alias] = [
            Sample(
                int(arrival),
                int(result.timestamps_ns[i]),
                result.frame_ids[i],
                {
                    **{k: values[i].item() for k, values in numeric.items()},
                    **{k: values[i] for k, values in result.records.items()},
                },
            )
            for i, arrival in enumerate(wrapper.arrivals)
        ]
    if not window.camera_info:
        window.camera_info = {
            "topic": TOPICS["camera"],
            "status": "missing" if include_camera else "disabled",
            "source_ns": None,
            "arrival_ns": None,
            "age_s": None,
            "color_space": "RGB",
        }
    return window


def export_snapshot(
    window: SnapshotWindow, result: FusionResult, output_dir
) -> dict[str, Path]:
    """Create a NEW directory, never overwrite an existing run."""
    from PIL import Image

    output = Path(output_dir).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    paths = {}
    if window.camera_rgb is not None:
        image_path = output / "front_camera.png"
        Image.fromarray(window.camera_rgb).save(image_path)
        paths["front_camera"] = image_path
    payload = dict(result.llm_input)
    payload["front_camera"] = {
        **window.camera_info,
        "path": "front_camera.png" if "front_camera" in paths else None,
    }
    max_age = payload["thresholds"]["max_age_s"]
    if (
        payload["front_camera"].get("age_s") is not None
        and payload["front_camera"]["age_s"] > max_age
    ):
        payload["front_camera"]["status"] = "stale"
    documents = {
        "all_objects": {
            "window": payload["window"],
            "all_objects": result.all_objects,
            "feature_definitions": payload["feature_definitions"],
        },
        "llm_input": payload,
        "fusion_debug": {
            "associations": result.associations,
            "data_quality": payload["data_quality"],
            "thresholds": payload["thresholds"],
        },
    }
    for name, document in documents.items():
        path = output / (name + ".json")
        with path.open("x", encoding="utf-8") as stream:
            json.dump(
                json_safe(document),
                stream,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
            stream.write("\n")
        paths[name] = path
    return paths


@dataclass
class SnapshotExtraction:
    window: SnapshotWindow
    fusion: FusionResult
    paths: dict[str, Path]


def extract_llm_snapshot(
    paths, *, output_dir, config=None, **window_options
) -> SnapshotExtraction:
    """Convenience API; caller can alternatively load/fuse/inspect/export separately."""
    if Path(output_dir).expanduser().exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    window = load_snapshot(paths, **window_options)
    result = fuse_snapshot(window, config)
    exported = export_snapshot(window, result, output_dir)
    # Keep the convenience result identical to the exported LLM document.
    result.llm_input["front_camera"]["path"] = (
        "front_camera.png" if "front_camera" in exported else None
    )
    return SnapshotExtraction(window, result, exported)
