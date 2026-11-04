"""Coordinate sample loading, prompt experiments, inference and neutral validation."""

from datetime import datetime, timezone
from functools import partial
from pathlib import Path
import shutil
from uuid import uuid4

from .config import ExperimentConfig, ModelConfig
from .inference.runner import ModelRunner
from .prompting.builder import PromptBuilder
from .review import ReviewExporter
from .run_loader import load_prompt, load_result
from .sample_loader import SampleLoader
from .types import ModelResult, PreparedPrompt
from .validation import compare_output, load_ground_truth
from .writer import ExperimentWriter, write_json


def new_run_id() -> str:
    """Create a portable unique run ID. Args: None. Returns: UTC timestamp plus suffix."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ_") + uuid4().hex[:8]


class LLMPipeline:
    """Run independent experiments on existing scene samples.

    Args: config specifies variants/models; builder and runner optionally provide
        explicit template/model extensions for applications or tests.
    """

    def __init__(
        self,
        config: ExperimentConfig,
        builder: PromptBuilder | None = None,
        runner: ModelRunner | None = None,
    ):
        """Store services without loading models. Args: config and optional services. Returns: None."""

        self.config = config
        self.builder = builder or PromptBuilder(config.resources)
        self.runner = runner or ModelRunner()
        self.loader = SampleLoader()
        self.writer = ExperimentWriter()

    def run(
        self,
        sample_directories: tuple[Path, ...],
        *,
        run_models: bool = False,
        run_id: str | None = None,
    ) -> tuple[Path, ...]:
        """Prepare all variants, optionally run all models, and write reviews.

        Args: sample_directories identifies completed samples; run_models explicitly
            enables weight loading; run_id optionally names a new run.
        Returns: One experiment directory per sample.
        """

        if not sample_directories:
            raise ValueError("At least one sample is required")

        if run_models and not self.config.models:
            raise ValueError("Model execution requires at least one configured model")

        for model in self.config.models:
            if model.id not in self.runner.factories:
                raise ValueError(f"Unknown model: {model.id}")

        prepared = self.prepare(sample_directories, run_id or new_run_id())
        print()
        for root, _ in prepared:
            load_ground_truth(root / "ground_truth.yaml")
        roots = {
            prompt.sample_id: root for root, prompts in prepared for prompt in prompts
        }
        prompts = tuple(prompt for _, group in prepared for prompt in group)
        lifecycles = {}

        if run_models:
            for model in self.config.models:
                callback = partial(self.save_result, roots, model)
                lifecycles[model.id] = self.runner.run(model, prompts, callback)

        for root, _ in prepared:
            ReviewExporter().export(root)
            status = "finished"
            if any(item["failed_requests"] for item in lifecycles.values()):
                status = "finished_with_errors"
            write_json(
                root / "completed.json",
                {
                    "status": status if run_models else "prepared_only",
                    "model_lifecycles": lifecycles,
                },
            )
        return tuple(root for root, _ in prepared)

    def prepare(
        self,
        directories: tuple[Path, ...],
        run_id: str,
    ) -> tuple[tuple[Path, tuple[PreparedPrompt, ...]], ...]:
        """Validate and render all inputs before starting experiment writes.

        Args: directories are source samples; run_id is a new shared identifier.
        Returns: Prepared run directories and saved prompt groups.
        """

        samples = [self.loader.load(path) for path in directories]
        ids = [sample.sample_id for sample in samples]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate sample IDs in one experiment")

        groups = [
            tuple(
                self.builder.build(sample, variant) for variant in self.config.variants
            )
            for sample in samples
        ]
        return tuple(
            self.writer.prepare(sample, prompts, self.config, run_id)
            for sample, prompts in zip(samples, groups)
        )

    def save_result(
        self,
        roots: dict[str, Path],
        model: ModelConfig,
        prompt: PreparedPrompt,
        result: ModelResult,
    ) -> None:
        """Persist each model answer immediately.

        Args: roots maps samples to runs; model identifies settings; prompt/result
            describe the completed request.
        Returns: None.
        """

        root = roots[prompt.sample_id]
        ground_truth = load_ground_truth(root / "ground_truth.yaml")
        comparison = compare_output(result, prompt, ground_truth)
        self.writer.write_result(root, prompt, model, result, comparison)


def validate_saved_run(root: Path, annotation: Path | None = None) -> Path:
    """Compare saved answers with a new manual annotation without model calls.

    Args: root is an experiment run; annotation defaults to the sample's current YAML.
    Returns: New validation directory with its annotation snapshot and review.
    """

    root = Path(root).resolve()
    if not (root / "prepared.json").is_file():
        raise ValueError("Expected a prepared LLM run")

    annotation = annotation or root.parent.parent / "ground_truth.yaml"
    ground_truth = load_ground_truth(annotation)
    target = root / "validations" / new_run_id()
    target.mkdir(parents=True)

    if annotation.exists():
        shutil.copyfile(annotation, target / "ground_truth.yaml")

    for path in sorted((root / "models").glob("*/*/result.json")):
        prompt = load_prompt(root, path.parent.name)
        comparison = compare_output(load_result(path), prompt, ground_truth)
        output = target / "models" / path.parent.parent.name / path.parent.name
        output.mkdir(parents=True)
        write_json(output / "validation.json", comparison)

    ReviewExporter().export(root, target / "review.md", validation_root=target)
    return target
