"""Load completed scene exports without replaying a ROS bag."""

import json
from pathlib import Path

from scene_pipeline.output.data import build_sample_data
from scene_pipeline.io.camera_views import side_image_filename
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
        data_path = directory / "sample_data.json"
        saved = None
        if data_path.exists():
            saved = json.loads(data_path.read_text(encoding="utf-8"))
        extensions = None if saved is None else saved.get("extensions")
        data = build_sample_data(scene, manifest, extensions)
        if saved is not None:
            if saved != data.to_dict():
                raise ValueError(f"Inconsistent sample_data.json in {directory}")

        image = directory / "camera.jpg"

        if (
            manifest.get("camera", {}).get("status") == "available"
            and not image.is_file()
        ):
            raise ValueError(f"Manifest references a missing camera image: {directory}")

        images = self._image_views(directory, data.extensions)
        if image.is_file():
            images["front"] = image
        return LoadedSample(
            manifest["sample_id"],
            directory,
            data,
            image if image.is_file() else None,
            manifest,
            images,
        )

    @staticmethod
    def _image_views(directory: Path, extensions: dict) -> dict[str, Path]:
        """Resolve only declared available side images with canonical basenames."""
        images = {}
        for view, metadata in extensions.get("cameras", {}).items():
            filename = side_image_filename(view)
            if metadata.get("status") != "available":
                continue
            if metadata.get("file") != filename:
                raise ValueError(f"Invalid camera filename for {view}")
            image = directory / filename
            if not image.is_file() or image.resolve().parent != directory:
                raise ValueError(f"Missing or external camera image: {image}")
            images[view] = image
        return images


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
