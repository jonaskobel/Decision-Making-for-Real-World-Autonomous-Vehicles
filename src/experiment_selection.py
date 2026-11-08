"""Load scene selections for experiments."""

from pathlib import Path

import yaml


def load_scenes_from_experiment(path: Path, experiment: str) -> dict[str, list[str]]:
    """Load named groups of scenes selected for an experiment.

    Args:
        path: Directory containing experiment selection files.
        experiment: Experiment name without the .yaml suffix, e.g. exp001.
    Returns: Scene names grouped by type. Raises: ValueError for invalid selections
        or duplicate types.
    """
    selected = path.expanduser().resolve() / f"{experiment}.yaml"
    document = yaml.safe_load(selected.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError(f"Expected a 'scenes' list in {selected}")

    groups = document.get("scenes")
    if not isinstance(groups, list):
        raise ValueError(f"Expected 'scenes' to be a list in {selected}")

    scenes: dict[str, list[str]] = {}
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError(f"Expected each scene group to be a mapping in {selected}")

        scene_type = group.get("type")
        scene_names = group.get("scenes")
        if (
            not isinstance(scene_type, str)
            or not isinstance(scene_names, list)
            or not all(isinstance(scene, str) for scene in scene_names)
        ):
            raise ValueError(
                f"Expected a string 'type' and a 'scenes' list of strings "
                f"for group {group!r} in {selected}"
            )
        if scene_type in scenes:
            raise ValueError(f"Duplicate scene type {scene_type!r} in {selected}")
        scenes[scene_type] = scene_names

    return scenes
