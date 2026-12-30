"""Export scenes, load existing samples, and execute LLM runs.

Examples from the project directory:
    python dev/run.py --run-scenes scene2.1 --no-plots
    python dev/run.py --run-experiment exp001
    python dev/run.py --load-scenes scene2.1 --prepare
    python dev/run.py --load-experiment exp001 --models baseline
    python dev/run.py --sample /path/to/sample_... --prepare

Loading selects the latest run containing completed samples for each scene.
--prepare creates all prompt variants and reviews without model calls.
--models selects an LLM configuration and executes its models and variants.
Each invocation logs its progress to log/run_<UTC-timestamp>.log.
"""

from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import logging
from pathlib import Path
import sys
from time import perf_counter

if __name__ == "__main__" and not __package__:
    sys.path.pop(0)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from logging.logger import Logger
from experiment_selection import load_scenes_from_experiment as load_selected_scenes
from llm_pipeline_old.config import load_config as load_llm_config
from llm_pipeline_old.pipeline import LLMPipeline
from llm_pipeline_old.sample_loader import discover_samples
from scenes import PipelineConfig, SampleWriter, ScenePipeline, TimeFrame
from scenes.config import (
    AnalysisConfig,
    QueueConfig,
    StoppedVehicleConfig,
    load_config as load_scene_config,
)

# Scenes: --prepare/--models use these defaults when no source is selected.
SAMPLES_DIR: str | Path | None = None
SCENE = "scene2.1"
SCENE_PROFILE: str | Path | None = "profile_02"
PLOTS = True

# LLM: --models enables inference; --prepare only prepares prompt variants.
MODELS = "baseline"
RUN_MODELS = True

# General output and configuration paths.
OUTPUT_DIR: str | Path | None = None
EXPERIMENTS = PROJECT_ROOT / "experiments" / "selections"
LLM_CONFIGS = PROJECT_ROOT / "experiments" / "configs"
LLM_PIPELINE_CONFIG = LLM_CONFIGS / f"{MODELS}.yaml"
SCENE_CONFIGS = SOURCE_ROOT / "scene_pipeline" / "params"
LOG_DIR = PROJECT_ROOT / "log"
LOGGER = logging.getLogger("vehicle_runs")


def latest_sample_run(scene: str, scene_type: str | None = None) -> Path:
    """Find the latest completed run for a scene.

    Args: scene is the alias; scene_type is the optional experiment group.
    Returns: Run directory in the current or legacy demo_<scene> layout.
    Raises: FileNotFoundError if no run contains completed samples.
    """
    root = PROJECT_ROOT / "samples"
    directories = {root / f"demo_{scene}"}
    if scene_type is not None:
        directories.update(
            {
                root / scene_type / scene,
                root / scene_type / f"demo_{scene}",
            }
        )
    else:
        directories.update(root.glob(f"*/{scene}"))
        directories.update(root.glob(f"*/demo_{scene}"))

    runs = {
        manifest.parent.parent
        for directory in directories
        for manifest in directory.glob("*/sample_*/manifest.json")
        if (manifest.parent / "scene.json").is_file()
    }
    if not runs:
        raise FileNotFoundError(
            f"No completed samples for {scene!r} under {root}. "
            "Use --run-scenes first or specify a directory with --sample."
        )
    return max(runs, key=lambda path: (path.name, str(path))).resolve()


def run_one_scene(
    scene: str,
    scene_type: str | None = None,
    output_dir: str | Path | None = None,
    *,
    plots: bool = PLOTS,
    scene_profile: str | Path | None = SCENE_PROFILE,
) -> Path:
    """Process a recording and export samples with an event log.

    Args: scene is the alias; scene_type selects the parent output directory.
        output_dir overrides the default samples/<type>/<scene>/<UTC-run> path.
        plots enables HTML plots; scene_profile selects a profile or, when None,
        the manual parameters defined below.
    Returns: Absolute output directory; existing samples are never overwritten.
    """
    if output_dir is None:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        scene_type = scene_type or scene.rsplit(".", 1)[0]
        output_dir = PROJECT_ROOT / "samples" / scene_type / scene / run_id
    output_dir = Path(output_dir).expanduser().resolve()

    if scene_profile is None:
        config = PipelineConfig(
            timeframe=TimeFrame(),
            observation_duration_s=5.0,
            max_age_s=0.5,
            history_s=60,
            rearm_duration_s=1,
            tick_s=0.1,
            camera_topic="/edgar/sensor/camera/basler/fron",
            camera_info_topic="/edgar/sensor/camera/basler/fron",
            camera_max_age_s=0.5,
            require_camera=True,
            stopped=StoppedVehicleConfig(
                opening_angle_deg=30,
                radius_m=40,
                min_distance_m=1,
                max_stationary_speed_mps=0.3,
                min_stationary_duration_s=1,
                min_vehicle_count=1,
                require_corridor_overlap=True,
            ),
            queue=QueueConfig(
                enabled=False,
                min_following_vehicle_count=2,
                max_longitudinal_gap_m=15,
                lateral_tolerance_m=1.5,
                max_speed_mps=0.5,
            ),
            analysis=AnalysisConfig(
                opening_angle_deg=100,
                radius_m=60,
                corridor_half_width_m=1.5,
                horizon_s=5,
                ego_length_m=4.8,
                ego_width_m=2.0,
                maneuver_context_radius_m=30.0,
            ),
        )
    else:
        profile = Path(scene_profile).expanduser()
        if profile.suffix not in {".yml", ".yaml"}:
            profile = SCENE_CONFIGS / f"{scene_profile}.yml"
        config = load_scene_config(profile.resolve())

    pipeline = ScenePipeline(config, plots=plots)
    writer = SampleWriter(output_dir)

    LOGGER.info(
        "Starting scene %s (type %s), observation duration %g s",
        scene,
        scene_type,
        config.observation_duration_s,
    )

    LOGGER.info("Output: %s", output_dir)

    started = perf_counter()
    sample_count = 0
    sample_timestamps_ns = []
    scenes_file = PROJECT_ROOT / "scenes" / "scenes.yml"
    with closing(pipeline.iter_samples(scene, config_path=scenes_file)) as samples:
        for sample in samples:
            sample_path = writer.write(sample)
            sample_count += 1
            sample_timestamps_ns.append(int(sample.data.scene["decision_time_ns"]))
            LOGGER.info("Sample %d saved: %s", sample_count, sample_path)

    events_path = writer.write_events(pipeline.events)
    if plots:
        writer.write_timeline(
            pipeline.plot_timeline(
                scene,
                sample_timestamps_ns,
                config_path=scenes_file,
            )
        )

    LOGGER.info(
        "Scene %s completed: %d messages, %d samples, %.1f s",
        scene,
        pipeline.message_count,
        sample_count,
        perf_counter() - started,
    )

    LOGGER.info("Event log: %s", events_path)

    if not sample_count:
        LOGGER.warning("Scene %s produced no completed samples", scene)
    return output_dir


def resolve_llm_config(value: str | Path) -> Path:
    """Resolve a configuration name or YAML path. Returns: Absolute path."""
    path = Path(value).expanduser()
    if path.parent == Path(".") and not path.suffix:
        path = LLM_CONFIGS / f"{path.name}.yaml"
    return path.resolve()


def run_samples(
    samples: tuple[Path, ...],
    *,
    run_models: bool | None = None,
    config_path: str | Path | None = None,
) -> tuple[Path, ...]:
    """Create all prompt variants, reviews, and optional model responses.

    Args: samples contains completed sample directories; run_models overrides
        RUN_MODELS; config_path selects the LLM configuration or uses the default.
    Returns: New LLM run directories with reviews and completed.json.
    """

    selected_config = resolve_llm_config(config_path or LLM_PIPELINE_CONFIG)
    config = load_llm_config(selected_config)
    execute_models = RUN_MODELS if run_models is None else run_models

    pipeline = LLMPipeline(config)
    LOGGER.info("LLM configuration: %s", selected_config)

    model_names = (
        ", ".join(model.id for model in config.models)
        if execute_models
        else "disabled (preparation only)"
    )

    LOGGER.info(
        "%d samples, %d prompt variants; models: %s",
        len(samples),
        len(config.variants),
        model_names,
    )
    started = perf_counter()
    outputs = pipeline.run(sample_directories=samples, run_models=execute_models)

    for output in outputs:
        LOGGER.info("LLM run: %s", output)
        LOGGER.info("Review: %s", output / "review.md")

    LOGGER.info(
        "LLM processing completed: %d runs, %.1f s; "
        "see completed.json in each run for its status",
        len(outputs),
        perf_counter() - started,
    )
    return outputs


def scene_runner(
    scene: str | list[str] | None = None,
    experiment: str | None = None,
    *,
    run_scenes_pipeline: bool = True,
    output_dir: str | Path | None = None,
    plots: bool = PLOTS,
    scene_profile: str | Path | None = SCENE_PROFILE,
) -> tuple[Path, ...]:
    """Create or load scene runs for aliases or an entire experiment.

    Args: scene contains one or more aliases; alternatively, experiment selects
        a YAML selection. run_scenes_pipeline enables new exports.
        output_dir, plots, and scene_profile only affect new exports.
    Returns: Run directories in selection order, selecting the latest when loading.
    """

    if scene is not None and experiment is not None:
        raise ValueError("Select either scenes or an experiment")

    if experiment is not None:
        groups = load_selected_scenes(path=EXPERIMENTS, experiment=experiment)
    else:
        names = [scene] if isinstance(scene, str) else scene
        if not names:
            raise ValueError("Select at least one scene or an experiment")

        groups: dict[str, list[str]] = {}
        for name in names:
            groups.setdefault(name.rsplit(".", 1)[0], []).append(name)

    selections = [(group, name) for group, names in groups.items() for name in names]

    if not selections:
        raise ValueError("The scene selection is empty")

    if len({name for _, name in selections}) != len(selections):
        raise ValueError("Each scene may only be selected once")

    selected_output = output_dir if output_dir is not None else OUTPUT_DIR
    outputs = []
    for scene_type, name in selections:
        if run_scenes_pipeline:
            target = selected_output
            if target is not None and len(selections) > 1:
                target = Path(target).expanduser() / scene_type / name
            output = run_one_scene(
                name,
                scene_type,
                target,
                plots=plots,
                scene_profile=scene_profile,
            )
        else:
            output = latest_sample_run(
                name,
                scene_type if experiment is not None else None,
            )
            LOGGER.info("Loading scene %s (type %s): %s", name, scene_type, output)

        outputs.append(output)
    return tuple(outputs)


def main(
    run_scenes_pipeline: bool = False,
    scene: str | list[str] | None = None,
    experiment: str | None = None,
    sample: str | Path | None = None,
    *,
    prepare: bool = False,
    models: str | Path | None = None,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
    plots: bool = PLOTS,
    scene_profile: str | Path | None = SCENE_PROFILE,
) -> tuple[Path, ...]:
    """Select the source and export scenes, prepare prompts, or execute models.

    Args: run_scenes_pipeline creates new samples; scene, experiment, and sample
        are alternative sources. prepare creates only prompts/reviews; models
        enables models from the named configuration. config_path overrides
        that configuration. The remaining parameters control scene exports.
    Returns: Scene run directories or new LLM run directories with prepare/models.
    """

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_logger = Logger(name=LOGGER.name, file=f"run_{run_id}", path=LOG_DIR)

    LOGGER.info("Run started; log file: %s", run_logger.file_path)
    started = perf_counter()

    if sum(value is not None for value in (scene, experiment, sample)) > 1:
        raise ValueError(
            "Scenes, experiment, and sample are mutually exclusive sources"
        )

    if prepare and models is not None:
        raise ValueError(
            "--prepare and --models are mutually exclusive execution modes"
        )

    if run_scenes_pipeline and sample is not None:
        raise ValueError(
            "An existing sample selection cannot be exported as a new scene"
        )

    if scene is None and experiment is None and sample is None:
        if run_scenes_pipeline or not (prepare or models is not None):
            raise ValueError(
                "Select a source using --run-scenes, --load-scenes, --run-experiment, "
                "--load-experiment, or --sample"
            )

        sample = SAMPLES_DIR
        if sample is None:
            scene = SCENE

    if sample is not None:
        directories = (Path(sample).expanduser().resolve(),)
        LOGGER.info("Loading samples from: %s", directories[0])
    else:
        directories = scene_runner(
            scene=scene,
            experiment=experiment,
            run_scenes_pipeline=run_scenes_pipeline,
            output_dir=output_dir,
            plots=plots,
            scene_profile=scene_profile,
        )

    outputs = directories
    if not run_scenes_pipeline or prepare or models is not None:
        # Check each scene so an empty scene in the experiment cannot be skipped.
        samples = tuple(
            dict.fromkeys(
                item
                for directory in directories
                for item in discover_samples([directory])
            )
        )

        LOGGER.info("%d completed samples selected", len(samples))
        if prepare or models is not None:
            outputs = run_samples(
                samples,
                run_models=models is not None,
                config_path=config_path or models or LLM_PIPELINE_CONFIG,
            )
    LOGGER.info(
        "Run completed: %d output directories, %.1f s",
        len(outputs),
        perf_counter() - started,
    )
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Scenes: Select one source, optionally with multiple aliases.
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--run-scenes",
        "--run-scene",
        "--scene",
        dest="run_scenes",
        nargs="+",
        help="Create new samples for the specified scenes.",
    )
    source.add_argument(
        "--load-scenes",
        "--load-scene",
        dest="load_scenes",
        nargs="+",
        help="Load the latest completed samples for the specified scenes.",
    )
    source.add_argument(
        "--run-experiment",
        "--run_experiment",
        dest="run_experiment",
        help="Create samples for every scene in an experiment selection, e.g. exp001.",
    )
    source.add_argument(
        "--load-experiment",
        dest="load_experiment",
        help="Load the latest samples for each scene in an experiment selection.",
    )
    source.add_argument(
        "--sample",
        "--samples",
        dest="sample",
        type=Path,
        help="Load an existing sample or an entire scene run.",
    )

    # LLM: Without a mode, only the scene source is processed.
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--prepare",
        "--prepare-only",
        dest="prepare",
        action="store_true",
        help="Create all prompts and reviews without model calls.",
    )
    mode.add_argument(
        "--models",
        "--run-models",
        dest="models",
        nargs="?",
        const=MODELS,
        metavar="CONFIG",
        help="Run models and templates from CONFIG "
        "(name or YAML path; default: baseline).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Override the LLM configuration, including for --prepare.",
    )

    # Scene exports: Options from run_scenes remain available.
    parser.add_argument(
        "--output",
        type=Path,
        help="Output directory for new samples; multiple scenes use subdirectories.",
    )
    parser.add_argument(
        "--no-plots",
        action="store_true",
        help="Export JSON, camera image, and manifest without HTML plots.",
    )
    parser.add_argument(
        "--scene-profile",
        default=SCENE_PROFILE,
        help="Scene profile name or YAML path (default: profile_02).",
    )
    args = parser.parse_args()
    if not any(
        (
            args.run_scenes,
            args.load_scenes,
            args.run_experiment,
            args.load_experiment,
            args.sample,
            args.prepare,
            args.models,
        )
    ):
        parser.error("Specify a source or --prepare/--models")
    if args.config is not None and not (args.prepare or args.models is not None):
        parser.error("--config requires --prepare or --models")

    if args.output is not None and not (args.run_scenes or args.run_experiment):
        parser.error("--output requires --run-scenes or --run-experiment")

    try:
        main(
            run_scenes_pipeline=args.run_scenes is not None
            or args.run_experiment is not None,
            scene=args.run_scenes or args.load_scenes,
            experiment=args.run_experiment or args.load_experiment,
            sample=args.sample,
            prepare=args.prepare,
            models=args.models,
            config_path=args.config,
            output_dir=args.output,
            plots=PLOTS and not args.no_plots,
            scene_profile=args.scene_profile,
        )
    except KeyboardInterrupt:
        LOGGER.warning("Run interrupted by user")
        raise SystemExit(130)

    except Exception:
        LOGGER.exception("Run failed")
        raise SystemExit(1)
