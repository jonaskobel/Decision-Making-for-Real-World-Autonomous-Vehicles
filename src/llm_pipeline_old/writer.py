"""Non-overwriting experiment artifacts inside each scene sample."""

from dataclasses import asdict, replace
from pathlib import Path
import shutil

import yaml

from .config import ExperimentConfig, ModelConfig, identifier
from .prompting.formatting import json_text
from .prompting.builder import digest
from .types import LoadedSample, PreparedPrompt, ModelResult
from .validation import annotation_draft
from scenes.io.camera_views import side_image_filename


def write_json(path: Path, document: object) -> None:
    """Create strict JSON exclusively.

    Args: path is a new file; document is JSON-compatible.
    Returns: None. Raises: FileExistsError instead of overwriting an artifact.
    """
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json_text(document) + "\n")


class ExperimentWriter:
    """Persist prepared prompts and results under one immutable run identifier."""

    def prepare(
        self,
        sample: LoadedSample,
        prompts: tuple[PreparedPrompt, ...],
        config: ExperimentConfig,
        run_id: str,
    ) -> tuple[Path, tuple[PreparedPrompt, ...]]:
        """Snapshot one sample and its prompts before loading any models.

        Args: sample is a completed export; prompts are its variants; config records
            settings; run_id names a new experiment beneath the sample.
        Returns: Run directory and prompts pointing to the frozen run image.
        """
        root = sample.directory / "llm_runs" / identifier(run_id)
        root.mkdir(parents=True, exist_ok=False)
        write_json(root / "sample_data.json", sample.data.to_dict())
        write_json(root / "source_manifest.json", sample.manifest)
        self.prepare_side_images(sample, root)
        if any(prompt.image is not None for prompt in prompts):
            shutil.copyfile(sample.image, root / "camera.jpg")
            image_hash = digest((root / "camera.jpg").read_bytes())
            for prompt in prompts:
                if (
                    prompt.image is not None
                    and image_hash != prompt.provenance["image_sha256"]
                ):
                    raise ValueError("Camera image changed during prompt preparation")
        self.prepare_annotation(
            sample,
            prompts[0].provenance["action_set"],
            root,
            prompts[0].response_schema,
        )
        saved = tuple(self.write_prompt(root, prompt) for prompt in prompts)
        write_json(
            root / "prepared.json",
            {
                "sample_id": sample.sample_id,
                "run_id": run_id,
                "variants": [asdict(item) for item in config.variants],
                "models": [asdict(item) for item in config.models],
                "resources": str(config.resources),
            },
        )
        return root, saved

    @staticmethod
    def prepare_side_images(sample: LoadedSample, root: Path) -> None:
        """Freeze declared side images as data artifacts, never as model attachments."""
        for role, view in sample.data.extensions.get("cameras", {}).items():
            filename = side_image_filename(role)
            if view.get("status") != "available":
                continue
            source = sample.directory / filename
            if view.get("file") != filename:
                raise ValueError(f"Invalid side camera filename for {role}")
            if (
                not source.is_file()
                or source.resolve().parent != sample.directory.resolve()
            ):
                raise ValueError(f"Missing or external side camera image: {source}")
            shutil.copyfile(source, root / filename)

    def prepare_annotation(
        self,
        sample: LoadedSample,
        action_set: str,
        root: Path,
        response_schema: dict | None = None,
    ) -> None:
        """Create a blank annotation if absent and preserve its exact run version.

        Args: sample identifies the folder; action_set seeds the draft; root is a new
            run; response_schema supplies draft fields, defaulting to legacy fields.
        Returns: None. Existing manual annotations are never modified.
        """
        path = sample.directory / "ground_truth.yaml"
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                yaml.safe_dump(
                    annotation_draft(sample.sample_id, action_set, response_schema),
                    stream,
                    sort_keys=False,
                )
        shutil.copyfile(path, root / "ground_truth.yaml")

    def write_prompt(self, root: Path, prompt: PreparedPrompt) -> PreparedPrompt:
        """Save an exact prompt with its resource snapshots.

        Args: root is the new sample run; prompt is one variant.
        Returns: Prompt referencing the run-local camera snapshot.
        """
        target = root / "prompts" / identifier(prompt.variant_id)
        target.mkdir(parents=True, exist_ok=False)
        (target / "prompt.txt").write_text(prompt.text, encoding="utf-8")
        write_json(target / "response_schema.json", prompt.response_schema)
        write_json(target / "provenance.json", prompt.provenance)
        image = root / "camera.jpg" if prompt.image is not None else None
        return replace(prompt, image=image)

    def write_result(
        self,
        root: Path,
        prompt: PreparedPrompt,
        model: ModelConfig,
        result: ModelResult,
        comparison: dict,
    ) -> None:
        """Save one generation and its neutral validation side by side.

        Args: root/variant/model identify the output; result preserves raw text;
            comparison contains schema diagnostics and manual expectations.
        Returns: None. Existing model/variant results cannot be overwritten.
        """
        target = root / "models" / identifier(model.id) / identifier(prompt.variant_id)
        target.mkdir(parents=True, exist_ok=False)
        (target / "response.txt").write_text(result.raw_text, encoding="utf-8")
        write_json(
            target / "result.json", dict(asdict(result), generation=asdict(model))
        )
        write_json(target / "validation.json", comparison)
