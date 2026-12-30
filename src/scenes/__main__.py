"""Run with PYTHONPATH=src python -m scene_pipeline --help."""

import argparse
from dataclasses import replace
from pathlib import Path
import json

from .config import PipelineConfig, load_config
from .types import TimeFrame
from .io.scene_loader import parse_time
from .pipeline import ScenePipeline
from .output.writer import SampleWriter


def parser() -> argparse.ArgumentParser:
    """Build command-line arguments. Returns: ArgumentParser."""
    result = argparse.ArgumentParser(
        description="Select confirmed driving-event samples from MCAP recordings."
    )
    source = result.add_mutually_exclusive_group(required=True)
    source.add_argument("--scene", help="Alias in scenes.yml")
    source.add_argument("--bag", nargs="+", help="One or more MCAP files")
    result.add_argument(
        "--scenes", default="scenes/scenes.yml", help="Scene configuration"
    )
    result.add_argument(
        "--output", default="samples", help="New sample output directory"
    )
    result.add_argument(
        "--config", help="Optional YAML hyperparameter file; CLI flags override it"
    )
    result.add_argument(
        "--start", help="Optional inclusive ISO timestamp or integer ns"
    )
    result.add_argument("--end", help="Optional exclusive ISO timestamp or integer ns")
    result.add_argument(
        "--observe", type=float, help="Continuous confirmation seconds (default 5)"
    )
    result.add_argument(
        "--angle", type=float, help="Full trigger sector angle (default 30)"
    )
    result.add_argument(
        "--radius", type=float, help="Trigger radius in metres (default 40)"
    )
    result.add_argument(
        "--stationary-speed", type=float, help="Stationary threshold m/s (default 0.3)"
    )
    result.add_argument(
        "--stationary-duration",
        type=float,
        help="Minimum observed stationary seconds (default 1)",
    )
    result.add_argument("--min-vehicles", type=int)
    result.add_argument(
        "--queue-count",
        type=int,
        help="Enable queue AND condition with this follower count",
    )
    result.add_argument(
        "--max-age", type=float, help="Maximum dynamic-data age seconds (default 0.5)"
    )
    result.add_argument("--camera-topic")
    result.add_argument("--camera-info-topic")
    result.add_argument("--allow-missing-camera", action="store_true")
    result.add_argument("--no-plots", action="store_true")
    result.add_argument(
        "--scan-only",
        action="store_true",
        help="Evaluate and report without writing samples",
    )
    result.add_argument(
        "--max-samples",
        type=int,
        help="Stop after this many confirmed exported samples",
    )
    return result


def main(argv=None) -> int:
    """Execute CLI.

    Args: argv is an optional argument list.
    Returns: Process status 0 on success; invalid arguments raise parser errors.
    """

    arguments = parser().parse_args(argv)

    if arguments.max_samples is not None and arguments.max_samples < 1:
        raise ValueError("--max-samples must be positive")

    config = configure(arguments)

    pipeline = ScenePipeline(
        config, plots=not arguments.no_plots and not arguments.scan_only
    )
    writer = SampleWriter(arguments.output)
    source = arguments.bag if arguments.bag else arguments.scene
    count = 0
    sample_timestamps_ns = []
    samples = pipeline.iter_samples(source, arguments.scenes)
    try:
        for sample in samples:
            count += 1
            sample_timestamps_ns.append(int(sample.data.scene["decision_time_ns"]))
            print(f"Confirmed {sample.sample_id}", flush=True)
            if not arguments.scan_only:
                print(writer.write(sample), flush=True)
            if arguments.max_samples is not None and count >= arguments.max_samples:
                break
    finally:
        samples.close()
    if not arguments.scan_only:
        writer.write_events(pipeline.events)
        if not arguments.no_plots:
            print(writer.write_timeline(pipeline.plot_timeline(
                source, sample_timestamps_ns, config_path=arguments.scenes,
            )), flush=True)
    print(
        json.dumps(
            {
                "samples": count,
                "messages": pipeline.message_count,
                "events": len(pipeline.events),
                "missing_topics": pipeline.run_metadata.get("missing_topics", []),
            },
            indent=2,
        )
    )
    return 0


def configure(arguments) -> PipelineConfig:
    """Apply explicit CLI overrides.

    Args: arguments is the parsed namespace.
    Returns: Config from defaults/YAML and only supplied command-line values.
    """

    config = load_config(arguments.config) if arguments.config else PipelineConfig()

    stopped = {
        "opening_angle_deg": arguments.angle,
        "radius_m": arguments.radius,
        "max_stationary_speed_mps": arguments.stationary_speed,
        "min_stationary_duration_s": arguments.stationary_duration,
        "min_vehicle_count": arguments.min_vehicles,
    }
    stopped = {key: value for key, value in stopped.items() if value is not None}

    config = replace(config, stopped=replace(config.stopped, **stopped))

    if arguments.queue_count is not None:
        config = replace(
            config,
            queue=replace(
                config.queue,
                enabled=True,
                min_following_vehicle_count=arguments.queue_count,
            ),
        )
    bounds = config.timeframe
    if arguments.start is not None or arguments.end is not None:
        bounds = TimeFrame(
            (
                parse_time(arguments.start)
                if arguments.start is not None
                else bounds.start_ns
            ),
            parse_time(arguments.end) if arguments.end is not None else bounds.end_ns,
        )

    overrides = {
        "observation_duration_s": arguments.observe,
        "max_age_s": arguments.max_age,
        "camera_topic": arguments.camera_topic,
        "camera_info_topic": arguments.camera_info_topic,
    }
    overrides = {key: value for key, value in overrides.items() if value is not None}

    if arguments.allow_missing_camera:
        overrides["require_camera"] = False
    return replace(config, timeframe=bounds, **overrides)


if __name__ == "__main__":
    raise SystemExit(main())
