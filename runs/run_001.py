"""Repeat frozen scene samples with one model session per scene and model.

From the project directory:
    python dev/run_repeated.py --samples samples/samples_profile_mvp/training \
        --config scene_labels_v3 --n-runs 5

Startup measures session.load(); result.elapsed_s measures a single generation,
including image preparation but excluding validation and file writes.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
import json
import logging
from pathlib import Path
import sys
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from logging.logger import ActionCodeFormatter
from llm_pipeline_old.config import (
    ExperimentConfig,
    ModelConfig,
    identifier,
    load_config,
)
from llm_pipeline_old.inference.registry import default_models
from llm_pipeline_old.inference.runner import generate_one
from llm_pipeline_old.pipeline import new_run_id
from llm_pipeline_old.prompting.builder import PromptBuilder
from llm_pipeline_old.review import ReviewExporter
from llm_pipeline_old.sample_loader import SampleLoader, discover_samples
from llm_pipeline_old.types import LoadedSample, ModelSession, PreparedPrompt
from llm_pipeline_old.validation import compare_output, load_ground_truth
from llm_pipeline_old.writer import ExperimentWriter, write_json

LOGGER = logging.getLogger("repeated_scene_runs")


def group_scenes(sample_directories: tuple[Path, ...]) -> tuple[tuple[Path, ...], ...]:
    """Group scene aliases within their explicit export directory.

    Args: sample_directories identifies completed sample directories.
    Returns: Scene groups without merging independent historical exports.
    Raises: ValueError for empty selection or missing scene identities.
    """
    directories = sorted(
        {Path(path).expanduser().resolve() for path in sample_directories}
    )
    if not directories:
        raise ValueError("At least one sample is required")

    groups = {}
    for directory in directories:

        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        scene_id = manifest.get("scene_id")

        if not isinstance(scene_id, str) or not scene_id.strip():
            raise ValueError(f"Missing scene_id in {directory / 'manifest.json'}")

        groups.setdefault((directory.parent, scene_id), []).append(directory)
    return tuple(tuple(paths) for paths in groups.values())


def load_and_sort_samples(scene: tuple[Path, ...]) -> tuple[LoadedSample, ...]:
    """Load one scene once and order its samples by actual decision time.

    Args: scene is a group of completed sample directories.
    Returns: Chronological samples, with stable sample-ID tie-breaking.
    Raises: ValueError when sample IDs repeat within the export group.
    """
    loader = SampleLoader()

    samples = [loader.load(path) for path in scene]
    ids = [sample.sample_id for sample in samples]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate sample IDs within one scene export")

    return tuple(
        sorted(
            samples,
            key=lambda sample: (
                int(sample.data.scene["decision_time_ns"]),
                sample.sample_id,
            ),
        )
    )


def build_prompts_once(
    samples: tuple[LoadedSample, ...], config: ExperimentConfig, builder: PromptBuilder
) -> dict[str, tuple[PreparedPrompt, ...]]:
    """Freeze each sample/variant input before any model is loaded.

    Args: samples are chronological; config selects variants; builder renders them.
    Returns: Unchanged prompt tuples keyed by sample identity.
    """
    return {
        sample.sample_id: tuple(
            builder.build(sample, variant) for variant in config.variants
        )
        for sample in samples
    }


def prepare_repeat_outputs(
    samples: tuple[LoadedSample, ...],
    prompts: dict[str, tuple[PreparedPrompt, ...]],
    n_runs: int,
    config: ExperimentConfig,
    writer: ExperimentWriter,
    run_id: str,
) -> dict[tuple[int, str], tuple[Path, tuple[PreparedPrompt, ...]]]:
    """Snapshot every repetition once while retaining the existing output layout.

    Args: samples/prompts are frozen; n_runs is positive; config/writer persist
        snapshots; run_id is the shared experiment prefix.
    Returns: Per-repetition roots and their run-local image/prompt references.
    Raises: FileExistsError rather than overwriting an existing repetition.
    """
    return {
        (repeat_index, sample.sample_id): writer.prepare(
            sample,
            prompts[sample.sample_id],
            config,
            f"{run_id}_rep{repeat_index:03d}",
        )
        for repeat_index in range(1, n_runs + 1)
        for sample in samples
    }


def run_samples(
    sample_directories: tuple[Path, ...],
    config: ExperimentConfig,
    *,
    n_runs: int = 1,
    run_id: str | None = None,
    factories: dict[str, Callable[[ModelConfig], ModelSession]] | None = None,
) -> tuple[Path, ...]:
    """Run the visible scene/model/repetition/sample/variant sequence.

    Args: sample_directories identifies exports; config selects models/variants;
        n_runs repeats each frozen input; run_id optionally fixes the batch name;
        factories optionally supplies unloaded model sessions for tests/extensions.
    Returns: New sample repetition roots, in scene/repetition/time order.
    Raises: Invalid selections, startup, write and unload failures propagate.
        Generation failures retain partial text and continue through generate_one.
    """
    if type(n_runs) is not int or n_runs < 1:
        raise ValueError("n_runs must be a positive integer")

    if not config.models:
        raise ValueError("At least one model is required")

    factories = default_models() if factories is None else factories
    for model_config in config.models:

        if model_config.id not in factories:
            raise ValueError(f"Unknown model: {model_config.id}")

    experiment_id = identifier(new_run_id() if run_id is None else run_id)
    scenes = group_scenes(sample_directories)
    builder, writer = PromptBuilder(config.resources), ExperimentWriter()
    all_roots = []

    for scene_index, scene in enumerate(scenes, start=1):

        samples = load_and_sort_samples(scene)
        prompts = build_prompts_once(samples, config, builder)
        outputs = prepare_repeat_outputs(
            samples, prompts, n_runs, config, writer, experiment_id
        )

        scene_id = samples[0].manifest["scene_id"]
        scene_export_dir = str(samples[0].directory.parent)
        first_root = outputs[1, samples[0].sample_id][0]
        startup_sessions = {
            model.id: {
                "startup_session_id": f"{experiment_id}_scene{scene_index:03d}_{model.id}",
                "startup_record": str(first_root / f"startup_{model.id}.json"),
            }
            for model in config.models
        }

        ground_truth, failed_by_root, lifecycles = {}, {}, {}
        for (repeat_index, sample_id), (root, _) in outputs.items():

            sample = next(item for item in samples if item.sample_id == sample_id)
            write_json(
                root / "repeat_context.json",
                {
                    "experiment_id": experiment_id,
                    "scene_id": scene_id,
                    "scene_export_dir": scene_export_dir,
                    "sample_id": sample_id,
                    "decision_time_ns": int(sample.data.scene["decision_time_ns"]),
                    "repeat_index": repeat_index,
                    "n_runs": n_runs,
                    "startup_sessions": startup_sessions,
                },
            )
            ground_truth[root] = load_ground_truth(root / "ground_truth.yaml")
            failed_by_root[root] = 0

        LOGGER.info(
            "Scene %s: %d samples, %d repetitions", scene_id, len(samples), n_runs
        )

        for model_config in config.models:

            session = factories[model_config.id](model_config)
            session_info = startup_sessions[model_config.id]
            startup_path = Path(session_info["startup_record"])

            try:
                started = perf_counter()
                try:
                    session.load()
                except Exception as error:
                    startup_s = perf_counter() - started
                    write_json(
                        startup_path,
                        {
                            **session_info,
                            "experiment_id": experiment_id,
                            "scene_id": scene_id,
                            "scene_export_dir": scene_export_dir,
                            "model_config_id": model_config.id,
                            "model_id": session.model_id,
                            "startup_s": startup_s,
                            "load_error": f"{type(error).__name__}: {error}",
                        },
                    )
                    raise
                startup_s = perf_counter() - started

                write_json(
                    startup_path,
                    {
                        **session_info,
                        "experiment_id": experiment_id,
                        "scene_id": scene_id,
                        "scene_export_dir": scene_export_dir,
                        "model_config_id": model_config.id,
                        "model_id": session.model_id,
                        "startup_s": startup_s,
                        "load_error": None,
                    },
                )
                lifecycles[model_config.id] = {
                    **session_info,
                    "scope": "scene",
                    "requests": 0,
                    "failed_requests": 0,
                }
                LOGGER.info(
                    "Scene %s, model %s startup: %.3f s",
                    scene_id,
                    model_config.id,
                    startup_s,
                )

                for repeat_index in range(1, n_runs + 1):

                    for sample in samples:

                        root, sample_prompts = outputs[repeat_index, sample.sample_id]
                        for prompt in sample_prompts:
                            result = generate_one(session, prompt)
                            comparison = compare_output(
                                result, prompt, ground_truth[root]
                            )
                            writer.write_result(
                                root, prompt, model_config, result, comparison
                            )
                            lifecycles[model_config.id]["requests"] += 1
                            lifecycles[model_config.id]["failed_requests"] += (
                                result.status != "ok"
                            )
                            failed_by_root[root] += result.status != "ok"
                            prediction = comparison["parsed_output"] or {}
                            action = "INVALID"
                            if comparison["output_schema_valid"]:
                                action = prediction.get(
                                    "action", prediction.get("recommendation", "N/A")
                                )
                            LOGGER.info(
                                "%s model=%s repeat=%d sample=%s variant=%s inference=%.3f s status=%s action=%s",
                                scene_id,
                                model_config.id,
                                repeat_index,
                                sample.sample_id,
                                prompt.variant_id,
                                result.elapsed_s,
                                result.status,
                                action,
                                extra={
                                    "predicted_action_code": action,
                                    "ground_truth_action_code": next(
                                        (
                                            row["expected"]
                                            for row in comparison["comparison"]
                                            if row["field"]
                                            in ("action", "recommendation")
                                        ),
                                        None,
                                    ),
                                },
                            )
            finally:
                session.unload()

        for root, _ in outputs.values():
            ReviewExporter().export(root)
            write_json(
                root / "completed.json",
                {
                    "status": (
                        "finished_with_errors" if failed_by_root[root] else "finished"
                    ),
                    "model_lifecycles": lifecycles,
                },
            )
            all_roots.append(root)
    return tuple(all_roots)


def resolve_config(value: str | Path) -> Path:
    """Resolve a config name or YAML path. Args: value identifies it. Returns: Path."""
    path = Path(value).expanduser()
    if path.parent == Path(".") and not path.suffix:
        path = PROJECT_ROOT / "experiments/configs" / f"{path.name}.yaml"

    return path.resolve()


def main(argv: list[str] | None = None) -> tuple[Path, ...]:
    """Parse CLI options and execute explicitly selected samples.

    Args: argv optionally supplies arguments for embedding/tests.
    Returns: Created repetition roots. Model loading only occurs after selection.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sample", "--samples", dest="samples", nargs="+", type=Path, required=True
    )
    parser.add_argument("--config", "--models", default="scene_labels_v2")
    parser.add_argument("--n-runs", type=int, default=5)
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)
    if args.n_runs < 1:
        parser.error("--n-runs must be positive")

    terminal_handler = logging.StreamHandler()
    terminal_handler.setFormatter(
        ActionCodeFormatter("%(asctime)s %(levelname)s %(message)s")
    )
    logging.basicConfig(level=logging.INFO, handlers=[terminal_handler])

    config = load_config(resolve_config(args.config))

    outputs = run_samples(
        discover_samples(args.samples),
        config,
        n_runs=args.n_runs,
        run_id=args.run_id,
    )

    for root in outputs:
        print(root)
    return outputs


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        LOGGER.warning("Repeated run interrupted")
        raise SystemExit(130)
    except Exception:
        LOGGER.exception("Repeated run failed")
        raise SystemExit(1)
