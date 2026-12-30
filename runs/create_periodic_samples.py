"""Create a periodic sample series after the first confirmed scene trigger.

From the project directory (also works when started from runs/):
    python runs/create_periodic_samples.py --scene scene2.1 --interval-s 2
    python runs/create_periodic_samples.py --scenes scene2.1 scene2.2 \
        --interval-s 2 --config profile_02
    python runs/create_periodic_samples.py --all-scenes --interval-s 2

Relative CLI paths resolve from PROJECT_ROOT. Each invocation creates a new
samples/samples_profile_periodic/<run>/<scene>/ directory. Each sample has its
own all/relevant plots and camera/data files; the scene has one shared timeline.

t0 defaults to the normal trigger confirmation: load a scene, wait for that
trigger, then sample at t0, t0+n, t0+2n until scene end, even after the trigger
becomes inactive or the vehicle mode changes. No duration/count cap is active
by default. --anchor trigger_start selects the earlier
first TRUE of that confirmed episode; both timestamps remain in the metadata.
Sampling continues independently of subsequent trigger state, on t0+k*interval,
until the selected stream/configured end or an optional duration/count limit.
Missing required images skip a grid point without shifting subsequent times.

Only public existing services are composed here. sample_at() replays the causal
recording prefix for each requested time; this trades additional reads for no
changes to the streaming core. No LLM or existing sample export is modified.
"""

from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import asdict, replace
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys
import traceback
from uuid import uuid4

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scenes import (
    PipelineConfig,
    SampleWriter,
    ScenePipeline,
    SceneSource,
    TimeFrame,
)
from scenes.config import load_config
from scenes.io.bag_reader import BagReader
from scenes.io.scene_loader import load_scene


def seconds_to_ns(value: float, *, allow_zero: bool = False) -> int:
    """Convert finite seconds exactly to integer nanoseconds.

    Args: value is an interval/duration; allow_zero permits a zero duration.
    Returns: Integer nanoseconds. Raises: ValueError for invalid/sub-ns values.
    """
    try:
        seconds = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError("Seconds must be finite numeric values") from error
    if not seconds.is_finite() or seconds < 0 or (seconds == 0 and not allow_zero):
        raise ValueError("Seconds must be finite and positive (duration may be zero)")
    nanoseconds = seconds * 1_000_000_000
    if nanoseconds != nanoseconds.to_integral_value():
        raise ValueError("Seconds must have at most nanosecond precision")
    return int(nanoseconds)


def scheduled_times(
    start_ns: int,
    end_ns: int,
    interval_ns: int,
    max_samples: int | None = None,
):
    """Yield an anchored integer grid, including an exact end boundary.

    Args: start/end are inclusive; interval_ns is positive; max_samples caps
        scheduled points including skipped images, rather than successful exports.
    Yields: (zero-based grid index, absolute receipt timestamp in nanoseconds).
    """
    if interval_ns <= 0:
        raise ValueError("interval_ns must be positive")
    if max_samples is not None and (type(max_samples) is not int or max_samples < 1):
        raise ValueError("max_samples must be a positive integer")
    count = max(0, (end_ns - start_ns) // interval_ns + 1)
    if max_samples is not None:
        count = min(count, max_samples)
    for index in range(count):
        yield index, start_ns + index * interval_ns


def scene_reader(source: SceneSource, pipeline: ScenePipeline):
    """Select the ordinary sample topics, including camera receipt timestamps.

    Args: source identifies the recording; pipeline supplies registry and camera.
    Returns: BagReader and available selected topics for the same replay clock.
    """
    reader = BagReader(source)
    available = reader.topics()
    topics = tuple(
        dict.fromkeys((*pipeline.registry.topics, pipeline.config.camera_topic))
    )
    return reader, tuple(topic for topic in topics if topic in available)


def selected_stream_bounds(
    source: SceneSource, pipeline: ScenePipeline
) -> tuple[int, int]:
    """Inspect the exact topic stream used by public timestamp sampling.

    Args: source is a resolved recording; pipeline supplies registry/camera topics.
    Returns: First/last selected receipt time. Raises: ValueError for empty stream.
    The full-recording timeline may include other topics and is not this bound.
    """
    reader, topics = scene_reader(source, pipeline)
    first_ns = last_ns = None
    with closing(reader.iter_messages(topics, TimeFrame())) as messages:
        for message in messages:
            if first_ns is None:
                first_ns = message.received_ns
            last_ns = message.received_ns
    if first_ns is None:
        raise ValueError(f"No selected scene messages in {source.name}")
    return first_ns, last_ns


def find_first_trigger(source: SceneSource, pipeline: ScenePipeline):
    """Detect confirmation without letting missing images hide a valid trigger.

    Args: source is resolved; pipeline supplies unchanged trigger/analysis services.
    Returns: The unexported camera-free probe sample or None, plus detector events.
    Event scope ends at the first confirmation, or at the detection window's end.
    """
    probe = ScenePipeline(
        replace(pipeline.config, require_camera=False, camera_topic=""),
        registry=pipeline.registry,
        trigger_groups=pipeline.groups,
        plots=False,
    )
    # Keep camera messages on the replay clock, but never feed the probe's image
    # buffer (camera_topic=""). Removing these receipts could hide a confirmation
    # deadline near the last non-camera message.
    reader, topics = scene_reader(source, pipeline)
    with closing(reader.iter_messages(topics, pipeline.config.timeframe)) as messages:
        with closing(probe.iter_from_messages(source, messages)) as generated:
            first = next(generated, None)
    return first, tuple(probe.events)


def write_shared_timeline(
    source: SceneSource,
    pipeline: ScenePipeline,
    writer: SampleWriter,
    timestamps: list[int],
) -> Path:
    """Write one trigger/speed overview for all successfully exported samples.

    Args: source/pipeline replay diagnostics; writer owns the scene directory;
        timestamps are actual exports, shown with the existing sample markers.
    Returns: One parent-level timeline HTML with the unchanged existing layout.
    """
    figure = pipeline.plot_timeline(source, timestamps)
    return writer.write_timeline(figure)


def create_scene_samples(
    source: SceneSource,
    config: PipelineConfig,
    output_dir: Path,
    *,
    interval_s: float = 5.0,
    duration_s: float | None = None,
    max_samples: int | None = None,
    anchor: str = "confirmed",
    registry=None,
    trigger_groups=None,
) -> dict:
    """Find the trigger, export a fixed sample grid and write one shared timeline.

    Args: source/config are existing pipeline inputs; output_dir must be new;
        interval_s sets the grid; duration_s optionally caps its inclusive horizon;
        max_samples caps scheduled slots; anchor is confirmed or trigger_start;
        registry/trigger_groups optionally supply reusable existing extensions.
    Returns: Series metadata, also saved as series.json after all outputs succeed.
    Raises: Source, extraction and write errors propagate; existing files are kept.
    """
    interval_ns = seconds_to_ns(interval_s)
    duration_ns = (
        None if duration_s is None else seconds_to_ns(duration_s, allow_zero=True)
    )
    if max_samples is not None and (type(max_samples) is not int or max_samples < 1):
        raise ValueError("max_samples must be a positive integer")
    if anchor not in ("confirmed", "trigger_start"):
        raise ValueError("anchor must be confirmed or trigger_start")

    output_dir = Path(output_dir).expanduser().resolve()
    pipeline = ScenePipeline(
        config, registry=registry, trigger_groups=trigger_groups, plots=True
    )
    output_dir.mkdir(parents=True, exist_ok=False)
    writer = SampleWriter(output_dir)
    result = {
        "scene_id": source.name,
        "source_recordings": [str(path) for path in source.paths],
        "interval_ns": interval_ns,
        "duration_ns": duration_ns,
        "max_samples": max_samples,
        "anchor_kind": anchor,
        "selection_timeframe": asdict(config.timeframe),
        "shared_timeline": "scene_timeline.html",
        "event_scope": "until_first_confirmation",
        "samples": [],
        "skipped": [],
    }

    # 1. Find one real trigger; the camera-free probe is never exported.
    trigger, events = find_first_trigger(source, pipeline)
    anchor_ns = None
    timestamps = []
    if trigger is None:
        result["status"] = "no_trigger"
    else:
        trigger_start = int(trigger.manifest["trigger_time_ns"])
        confirmed = int(trigger.manifest["confirmation_time_ns"])
        anchor_ns = confirmed if anchor == "confirmed" else trigger_start
        origin = {
            "trigger_start_ns": str(trigger_start),
            "trigger_confirmation_ns": str(confirmed),
            "anchor_time_ns": str(anchor_ns),
            "anchor_kind": anchor,
            "trigger_group": trigger.manifest["trigger_group"],
            "trigger_anchors": trigger.manifest["trigger_anchors"],
        }
        result["origin"] = origin

        # 2. Clip the grid explicitly: sample_at itself ignores config.timeframe.
        first_ns, last_ns = selected_stream_bounds(source, pipeline)
        end_ns = last_ns
        if config.timeframe.end_ns is not None:
            end_ns = min(end_ns, config.timeframe.end_ns - 1)
        if duration_ns is not None:
            end_ns = min(end_ns, anchor_ns + duration_ns)
        result.update(
            selected_stream_start_ns=str(first_ns),
            selected_stream_end_ns=str(last_ns),
            sampling_end_ns=str(end_ns),
        )

        # 3. Reuse causal timestamp analysis, camera selection and both scene plots.
        for index, timestamp_ns in scheduled_times(
            anchor_ns, end_ns, interval_ns, max_samples
        ):
            sample = pipeline.sample_at(source, timestamp_ns=timestamp_ns)
            if sample is None:
                result["skipped"].append(
                    {
                        "sample_index": index,
                        "timestamp_ns": str(timestamp_ns),
                        "reason": "missing_fresh_camera",
                    }
                )
                continue
            context = {
                **origin,
                "interval_ns": interval_ns,
                "sample_index": index,
                "offset_ns": timestamp_ns - anchor_ns,
                "shared_timeline": "../scene_timeline.html",
            }
            sample = replace(
                sample, manifest={**sample.manifest, "periodic_sampling": context}
            )
            path = writer.write(sample)
            timestamps.append(timestamp_ns)
            result["samples"].append(
                {
                    "sample_index": index,
                    "timestamp_ns": str(timestamp_ns),
                    "sample_id": sample.sample_id,
                    "directory": path.name,
                }
            )
        result["status"] = "created" if timestamps else "no_samples"

    # 4. All samples share exactly one parent-level trigger/speed timeline.
    writer.write_events(events)
    write_shared_timeline(source, pipeline, writer, timestamps)
    with (output_dir / "series.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    return result


def project_path(value: str | Path) -> Path:
    """Resolve explicit CLI paths from the project, independent of working directory."""
    path = Path(value).expanduser()
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


def load_scene_aliases(path: Path) -> list[str]:
    """Read all scene aliases from the existing scene-list format.

    Args: path is the scenes YAML file. Returns: Aliases in their original order.
    Raises: ValueError for a malformed or empty scene list.
    """
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    records = document.get("scenes") if isinstance(document, dict) else None
    if not isinstance(records, list) or not records:
        raise ValueError(f"Expected a nonempty scenes list in {path}")
    aliases = [
        record.get("alias") if isinstance(record, dict) else None for record in records
    ]
    if not all(isinstance(alias, str) and alias.strip() for alias in aliases):
        raise ValueError(f"Every scene needs a nonempty string alias in {path}")
    return aliases


def main(argv: list[str] | None = None) -> int:
    """Export selected scene aliases into a new experiment directory.

    Args: argv optionally supplies CLI arguments. Returns: 0 if every scene exports
        samples, otherwise 1; errors are reported per scene and remaining scenes run.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--scene", "--scenes", dest="scenes", nargs="+")
    selection.add_argument(
        "--all-scenes",
        action="store_true",
        help="Process every alias in --scenes-file.",
    )
    parser.add_argument(
        "--scenes-file", type=Path, default=PROJECT_ROOT / "scenes/scenes.yml"
    )
    parser.add_argument(
        "--config",
        default="profile_02",
        help="Scene profile name or project-relative YAML path.",
    )
    parser.add_argument(
        "--output", type=Path, default=PROJECT_ROOT / "samples/samples_profile_periodic"
    )
    parser.add_argument("--interval-s", type=float, default=5.0)
    parser.add_argument(
        "--duration-s",
        type=float,
        help="Optional inclusive horizon after t0; otherwise use scene end.",
    )
    parser.add_argument(
        "--max-samples", type=int, help="Cap scheduled slots, including skipped images."
    )
    parser.add_argument(
        "--anchor", choices=("confirmed", "trigger_start"), default="confirmed"
    )
    args = parser.parse_args(argv)
    scenes_file = project_path(args.scenes_file)
    if args.all_scenes:
        args.scenes = load_scene_aliases(scenes_file)
    seconds_to_ns(args.interval_s)
    if args.duration_s is not None:
        seconds_to_ns(args.duration_s, allow_zero=True)
    if args.max_samples is not None and args.max_samples < 1:
        parser.error("--max-samples must be positive")
    if len(args.scenes) != len(set(args.scenes)):
        parser.error("Scene aliases must be unique")
    for alias in args.scenes:
        if alias in ("", ".", "..") or Path(alias).name != alias:
            parser.error("Scene aliases must be directory basenames")
    profile = Path(args.config)
    if profile.parent == Path(".") and not profile.suffix:
        profile = PROJECT_ROOT / "src/scene_pipeline/params" / f"{profile.name}.yml"
    config = load_config(project_path(profile))
    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ") + "_" + uuid4().hex[:8]
    )
    output = project_path(args.output) / run_id
    output.mkdir(parents=True, exist_ok=False)
    results = []
    print(f"Periodic sample experiment: {output}", flush=True)
    for alias in args.scenes:
        try:
            source = load_scene(alias, scenes_file)
            result = create_scene_samples(
                source,
                config,
                output / alias,
                interval_s=args.interval_s,
                duration_s=args.duration_s,
                max_samples=args.max_samples,
                anchor=args.anchor,
            )
            print(
                f"{alias}: {result['status']}, {len(result['samples'])} samples",
                flush=True,
            )
        except Exception as error:
            traceback.print_exc()
            result = {
                "scene_id": alias,
                "status": "error",
                "error": f"{type(error).__name__}: {error}",
            }
        results.append(result)
        with (output / "results.json").open("w", encoding="utf-8") as stream:
            json.dump(results, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    return int(any(result["status"] != "created" for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
