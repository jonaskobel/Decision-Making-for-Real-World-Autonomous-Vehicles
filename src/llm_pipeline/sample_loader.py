"""Load completed scene exports without replaying a ROS bag."""

import json
from pathlib import Path

from scene_pipeline.output.data import build_sample_data
from .types import LoadedSample


class SampleLoader:
    """Reader for current and older completed sample directories."""

    def load(self, directory: str | Path) -> LoadedSample:
        """Load scene facts, provenance and a lazy image reference.

        Args: directory contains scene.json and the completion marker manifest.json.
        Returns: Relevant-only sample; manual annotations are never read here.
        Raises: ValueError for inconsistent sample data or missing required image.
        """

        directory = Path(directory).resolve()
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        scene = json.loads((directory / "scene.json").read_text(encoding="utf-8"))
        data = build_sample_data(scene, manifest)
        data_path = directory / "sample_data.json"

        if data_path.exists():
            saved = json.loads(data_path.read_text(encoding="utf-8"))
            if saved != data.to_dict():
                raise ValueError(f"Inconsistent sample_data.json in {directory}")

        image = directory / "camera.jpg"

        if (
            manifest.get("camera", {}).get("status") == "available"
            and not image.is_file()
        ):
            raise ValueError(f"Manifest references a missing camera image: {directory}")

        return LoadedSample(
            manifest["sample_id"],
            directory,
            data,
            image if image.is_file() else None,
            manifest,
        )


def discover_samples(paths: list[str | Path]) -> tuple[Path, ...]:
    """Find completed samples beneath explicit files/directories.

    Args: paths contains sample directories or run roots.
    Returns: Sorted unique sample paths; llm_runs provenance is excluded.
    Raises: ValueError when no completed samples exist.
    """

    found = set()

    for value in paths:
        path = Path(value).resolve()
        candidates = (
            [path]
            if (path / "scene.json").is_file()
            else [
                item.parent
                for item in path.rglob("scene.json")
                if "llm_runs" not in item.relative_to(path).parts
            ]
        )
        found.update(item for item in candidates if (item / "manifest.json").is_file())

    if not found:
        raise ValueError("No completed scene samples found")

    return tuple(sorted(found))
