"""Non-overwriting sample export; manifest is the completion marker."""

import json
from pathlib import Path

from ..types import LLMSample
from .summary import validate_summary
from .data import build_sample_data
from ..io.camera_views import side_image_filename
from .context import validate_extensions


def validate_image_views(metadata, images) -> None:
    """Require side-image files and availability metadata to describe the same views."""
    expected = {
        role for role, view in metadata.items() if view.get("status") == "available"
    }
    if expected != set(images):
        raise ValueError("Side-camera bytes do not match available image metadata")
    for role in expected:
        if metadata[role].get("file") != side_image_filename(role):
            raise ValueError(f"Invalid side camera filename for {role}")


class SampleWriter:
    """Disk output.

    Args: directory is the destination root. Existing sample directories are not overwritten.
    """

    def __init__(self, directory: str | Path):
        """Store destination. Args: directory is a path. Returns: None."""
        self.directory = Path(directory)

    def write(self, sample: LLMSample) -> Path:
        """Persist a sample.

        Args: sample contains JSON, optional image and Plotly figures.
        Returns: Created directory; incomplete directories have no manifest.
        Raises: FileExistsError for an existing sample.
        """
        validate_summary(sample.summary)
        data = sample.data or build_sample_data(sample.summary, sample.manifest)
        validate_extensions(dict(data.extensions))
        validate_image_views(data.extensions.get("cameras", {}), sample.images_jpeg)
        manifest = json.dumps(
            sample.manifest, ensure_ascii=False, indent=2, allow_nan=False
        )
        target = self.directory / sample.sample_id
        target.mkdir(parents=True, exist_ok=False)
        (target / "sample_data.json").write_text(
            json.dumps(data.to_dict(), ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        (target / "scene.json").write_text(
            json.dumps(sample.summary, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        if sample.image_jpeg is not None:
            (target / "camera.jpg").write_bytes(sample.image_jpeg)
        for view, image in sample.images_jpeg.items():
            (target / side_image_filename(view)).write_bytes(image)
        for name, figure in sample.plots.items():
            figure.write_html(
                str(target / f"scene_{name}.html"),
                include_plotlyjs=True,
                auto_play=False,
            )
        (target / "manifest.json").write_text(manifest, encoding="utf-8")
        return target

    def write_timeline(self, figure, filename: str = "scene_timeline.html") -> Path:
        """Write one full-recording overview beside the sample directories.

        Args: figure is a Plotly figure; filename is a new basename.
        Returns: Created path. Raises: FileExistsError for an existing file.
        """
        if Path(filename).name != filename:
            raise ValueError("filename must be a basename")
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / filename
        html = figure.to_html(include_plotlyjs=True, auto_play=False)
        with target.open("x", encoding="utf-8") as stream:
            stream.write(html)
        return target

    def write_events(self, events, filename: str = "events.jsonl") -> Path:
        """Write episode audit records.

        Args: events is a JSON-compatible iterable; filename is a new basename.
        Returns: Created audit path. Raises: FileExistsError rather than overwriting.
        """
        if Path(filename).name != filename:
            raise ValueError("filename must be a basename")
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / filename
        with target.open("x", encoding="utf-8") as stream:
            for event in events:
                stream.write(
                    json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n"
                )
        return target
