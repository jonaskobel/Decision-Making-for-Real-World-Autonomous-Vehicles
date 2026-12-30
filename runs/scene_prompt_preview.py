"""Shared single-scene sample and prompt preview; no model inference or labels."""

from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
for package_root in (PROJECT_ROOT, PROJECT_ROOT / "src"):
    if str(package_root) not in sys.path:
        sys.path.insert(0, str(package_root))

from scenes import ScenePipeline, SceneSource, SampleWriter, TimeFrame
from scenes.config import load_config as load_scene_config
from scenes.io.bag_reader import BagReader
from scenes.io.scene_loader import load_scene
from llm_pipeline_old.config import load_config as load_experiment
from llm_pipeline_old.prompting.builder import PromptBuilder
from llm_pipeline_old.sample_loader import SampleLoader
from llm_pipeline_old.writer import write_json
from runs.create_periodic_samples import seconds_to_ns

EXPERIMENTS = {
    "compact_history": ("profile_02", "compact_history"),
    "balanced_objects": ("profile_balanced_context", "balanced_context"),
    "structured_history": ("profile_balanced_context", "structured_history"),
}


def parse_arguments(experiment: str, argv: list[str] | None) -> argparse.Namespace:
    """Parse preview controls; sample selection remains explicit and causal."""
    if experiment not in EXPERIMENTS:
        raise ValueError(f"Unknown scene preview: {experiment}")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", default="scene2.1")
    parser.add_argument("--bag", nargs="+", type=Path, help="MCAP files or directories")
    parser.add_argument("--output", type=Path, help="New preview directory")
    parser.add_argument("--no-plots", action="store_true")
    parser.add_argument(
        "--prompt-version",
        type=int,
        choices=(1, 2),
        default=1,
        help="Prompt and action contract version (default: 1)",
    )
    clock = parser.add_mutually_exclusive_group()
    clock.add_argument("--timestamp-ns", type=int, help="Inclusive receipt-time cutoff")
    clock.add_argument(
        "--offset-s", help="Seconds after the first primary-topic receipt"
    )
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.scene):
        parser.error("--scene must be a portable scene name")
    if args.timestamp_ns is not None and args.timestamp_ns < 0:
        parser.error("--timestamp-ns must be nonnegative")
    if args.offset_s is not None:
        try:
            args.offset_ns = seconds_to_ns(args.offset_s, allow_zero=True)
        except ValueError as error:
            parser.error(str(error))
    else:
        args.offset_ns = None
    return args


def resolve_source(scene: str, bags: list[Path] | None) -> SceneSource:
    """Resolve explicit recordings or the alias, with the known local scene fallback.

    Args: scene is the recorded alias; bags overrides paths without adding labels.
    Returns: Validated source. No scene description is passed to the prompt.
    """
    if bags:
        source = load_scene(bags)
        return SceneSource(scene, source.paths)
    scenes_file = PROJECT_ROOT / "scenes" / "scenes.yml"
    try:
        return load_scene(scene, config_path=scenes_file)
    except FileNotFoundError:
        local = Path.home() / "Documents" / "Semesterarbeit" / "scen2" / "scen2.1"
        if scene != "scene2.1" or not local.is_dir():
            raise
        return SceneSource(scene, load_scene(local).paths)


def recording_start(source: SceneSource, pipeline: ScenePipeline) -> int:
    """Read the first ordinary selected receipt without extending the old clock.

    Side-camera topics are intentionally excluded, as in periodic sample scheduling.
    """
    reader = BagReader(source)
    available = reader.topics()
    topics = tuple(
        topic
        for topic in dict.fromkeys(
            (*pipeline.registry.topics, pipeline.config.camera_topic)
        )
        if topic in available
    )
    with closing(reader.iter_messages(topics, TimeFrame())) as messages:
        first = next(messages, None)
    if first is None:
        raise ValueError(f"No selected scene messages in {source.name}")
    return first.received_ns


def select_sample(
    pipeline: ScenePipeline,
    source: SceneSource,
    timestamp_ns: int | None,
    offset_ns: int | None,
):
    """Choose one confirmed sample or an explicitly requested timestamp sample."""
    if offset_ns is not None:
        timestamp_ns = recording_start(source, pipeline) + offset_ns
    if timestamp_ns is not None:
        sample = pipeline.sample_at(source, timestamp_ns=timestamp_ns)
    else:
        with closing(pipeline.iter_samples(source)) as samples:
            sample = next(samples, None)
    if sample is None:
        raise ValueError(
            "No sample available: no confirmation or no fresh required front image"
        )
    return sample


def output_directory(experiment: str, scene: str, requested: Path | None) -> Path:
    """Choose a new destination; caller creates it exclusively after input selection."""
    if requested is not None:
        target = requested.expanduser().resolve()
    else:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        target = (
            PROJECT_ROOT
            / "samples"
            / "prompt_previews"
            / experiment
            / scene
            / (run_id + "_" + uuid4().hex[:8])
        )
    if target.exists():
        raise FileExistsError(f"Preview output already exists: {target}")
    return target


def export_preview(
    target: Path, sample, profile: Path, experiment_path: Path, experiment_name: str
) -> Path:
    """Export sample, exact prepared prompt and a final preview completion record."""
    experiment = load_experiment(experiment_path)
    if len(experiment.variants) != 1:
        raise ValueError("A scene preview needs exactly one explicit prompt variant")
    target.mkdir(parents=True, exist_ok=False)
    sample_path = SampleWriter(target).write(sample)
    loaded = SampleLoader().load(sample_path)
    variant = experiment.variants[0]
    prompt = PromptBuilder(experiment.resources).build(loaded, variant)
    (target / "prompt.txt").write_text(prompt.text, encoding="utf-8")
    write_json(target / "response_schema.json", prompt.response_schema)
    write_json(target / "prompt_provenance.json", prompt.provenance)
    shutil.copyfile(profile, target / "scene_profile.yml")
    write_json(
        target / "experiment.yml",
        {
            "resources": str(experiment.resources),
            "variants": [asdict(variant) for variant in experiment.variants],
            "models": [asdict(model) for model in experiment.models],
        },
    )
    write_json(
        target / "preview.json",
        {
            "status": "complete",
            "experiment": experiment_name,
            "scene_id": sample.manifest["scene_id"],
            "sample_id": sample.sample_id,
            "sample_directory": str(sample_path),
            "source_recordings": sample.manifest["source_recordings"],
            "scene_profile": profile.name,
            "variant": variant.id,
            "source_experiment": str(experiment_path),
            "decision_time_ns": loaded.data.scene["decision_time_ns"],
            "confirmation_time_ns": sample.manifest.get("confirmation_time_ns"),
            "observation_duration_s": sample.manifest["config"][
                "observation_duration_s"
            ],
            "prompt_file": "prompt.txt",
            "prompt_characters": len(prompt.text),
            "selected_object_count": len(loaded.data.objects),
            "selected_object_ids": list(loaded.data.object_ids),
            "object_selection": loaded.data.quality.get(
                "object_selection", {"policy": "legacy"}
            ),
            "history_in_prompt": experiment_name != "balanced_objects",
            "available_history_snapshots": len(
                loaded.data.extensions["history"]["snapshots"]
            ),
            "front_image_attached": prompt.image is not None,
            "side_images_stored": sorted(
                view for view in loaded.images if view != "front"
            ),
            "output_fields": prompt.response_schema["required"],
            "models_executed": 0,
        },
    )
    print(f"Scene: {sample.manifest['scene_id']} | profile: {profile.stem}")
    print(f"Decision: {loaded.data.scene['decision_time_ns']} ns")
    print(f"Sample: {sample_path}")
    print(f"Prompt: {target / 'prompt.txt'}\n")
    print(prompt.text)
    return target


def main(experiment: str, argv: list[str] | None = None) -> Path:
    """Run one controlled scene preview without importing or starting model adapters."""
    args = parse_arguments(experiment, argv)
    profile_name, experiment_name = EXPERIMENTS[experiment]
    profile = PROJECT_ROOT / "src" / "scene_pipeline" / "params" / f"{profile_name}.yml"
    experiment_file = f"{experiment_name}_v{args.prompt_version}.yaml"
    experiment_path = PROJECT_ROOT / "experiments" / "configs" / experiment_file
    target = output_directory(experiment, args.scene, args.output)
    source = resolve_source(args.scene, args.bag)
    pipeline = ScenePipeline(load_scene_config(profile), plots=not args.no_plots)
    sample = select_sample(pipeline, source, args.timestamp_ns, args.offset_ns)
    return export_preview(target, sample, profile, experiment_path, experiment)
