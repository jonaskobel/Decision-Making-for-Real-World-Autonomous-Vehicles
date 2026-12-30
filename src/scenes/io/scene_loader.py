"""Resolve files without loading or modifying recordings."""

from datetime import datetime
from pathlib import Path
from collections.abc import Sequence

import yaml

from ..types import SceneSource


def parse_time(value: str | int | None) -> int | None:
    """Parse a timestamp without rounding nanoseconds through float.

    Args: value is integer ns, an ISO timestamp with timezone, or None.
    Returns: Integer Unix nanoseconds or None.
    """

    if value is None or isinstance(value, int):
        return value

    if value.lstrip("-").isdigit():
        return int(value)

    text = value.replace("Z", "+00:00")
    fraction = ""
    if "." in text:
        prefix, tail = text.split(".", 1)
        digits = len(tail) - len(tail.lstrip("0123456789"))
        fraction = tail[:digits]
        text = prefix + tail[digits:]
    date = datetime.fromisoformat(text)

    if date.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")

    if len(fraction) > 9:
        raise ValueError("At most nine fractional digits are supported")

    epoch = datetime.fromisoformat("1970-01-01T00:00:00+00:00")
    delta = date - epoch
    seconds = delta.days * 86400 + delta.seconds
    return seconds * 1_000_000_000 + int(fraction.ljust(9, "0") or "0")


def load_scene(
    source: str | Path | Sequence[str | Path],
    config_path: str | Path | None = None,
) -> SceneSource:
    """Resolve a scene alias, MCAP files, or recording directories.

    Args:
        source: Alias, file, directory, or an ordered sequence of paths.
            Directories include all .mcap files recursively, sorted by path.
        config_path: YAML containing a scenes list; needed for aliases.
    Returns: Validated SceneSource.
    """

    if not isinstance(source, (str, Path)):
        paths = expand_recording_paths(source)
        return validate_source(SceneSource("recording", paths))

    path = Path(source).expanduser()

    if path.is_file():
        return validate_source(SceneSource(path.stem, (path.resolve(),)))

    if path.is_dir():
        return validate_source(SceneSource(path.name, expand_recording_paths([path])))

    if config_path is None:
        raise ValueError("Supply a file/directory path or config_path for a scene alias")

    config_path = Path(config_path).resolve()
    records = yaml.safe_load(config_path.read_text())["scenes"]
    matches = [item for item in records if item["alias"] == str(source)]

    if len(matches) != 1:
        raise ValueError(f"Expected one scene named {source!r}")

    entries = matches[0]["paths"]
    if isinstance(entries, str):
        entries = [entries]
    paths = expand_recording_paths(entries, base_dir=config_path.parent)
    return validate_source(SceneSource(str(source), paths))


def expand_recording_paths(
    entries: Sequence[str | Path], base_dir: Path | None = None
) -> tuple[Path, ...]:
    """Expand directories to sorted MCAP paths; preserve explicit file order."""
    paths = []
    for entry in entries:
        path = Path(entry).expanduser()
        if base_dir is not None:
            path = base_dir / path
        path = path.resolve()
        if path.is_dir():
            files = sorted(p.resolve() for p in path.rglob("*.mcap") if p.is_file())
            if not files:
                raise ValueError(f"No .mcap files found in directory: {path}")
            paths.extend(files)
        else:
            paths.append(path)
    return tuple(paths)


def validate_source(source: SceneSource) -> SceneSource:
    """Validate recording paths.

    Args: source is a resolved recording.
    Returns: The source. Raises: ValueError/FileNotFoundError for invalid paths.
    """

    if not source.paths or len(set(source.paths)) != len(source.paths):
        raise ValueError("Supply at least one file and no duplicate paths")

    for path in source.paths:
        if not path.is_file():
            raise FileNotFoundError(path)

    return source
