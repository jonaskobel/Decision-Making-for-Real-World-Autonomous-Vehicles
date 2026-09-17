"""Load a scene definition and validate its MCAP paths without decoding messages.

Requires PyYAML. Usage from Python::

    from data_pipeline.scene_loader import load_scene
    scene = load_scene("scene1", description=True)
    paths = scene.paths

Usage from the repository root::

    PYTHONPATH=src python -m data_pipeline.scene_loader scene1
    PYTHONPATH=src python -m data_pipeline.scene_loader scene2 --no-description

Pass scene.paths as path to ROS2.ros_bag_extract, ROS2.ros_bag_inspect, or
ROS2.ros_bag_to_pandas to process all scene files together. Each extraction run
needs fresh feature extractors, which are finalized once after all files.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import yaml

DEFAULT_SCENES_PATH = Path(
    "/Users/jonaskobel/Library/Mobile Documents/com~apple~CloudDocs/TUM /Semesterarbeit/Decision-Making-for-Real-World-Autonomous-Vehicles/scenes/scenes.yml"
)


@dataclass(frozen=True, slots=True)
class Scene:
    """Scene metadata and absolute file paths in YAML order, not time order."""

    alias: str
    description: str
    paths: tuple[Path, ...]


def load_scene(
    alias: str,
    description: bool = True,
    *,
    config_path: str | Path = DEFAULT_SCENES_PATH,
) -> Scene:
    """Resolve an alias, check its files, and optionally print its description.

    Relative bag paths are resolved against the YAML file's directory. Absolute
    paths and '~' are supported. Bag contents are read later by the ROS pipeline.
    Pass config_path explicitly when using a separately installed package.

    Raises ValueError for malformed definitions, KeyError for unknown aliases,
    and FileNotFoundError for missing configuration or selected bag files.
    """
    if not isinstance(alias, str) or not alias.strip():
        raise ValueError("Der Szenenalias muss ein nicht leerer String sein.")
    if not isinstance(description, bool):
        raise TypeError("description muss True oder False sein.")

    config_path = Path(config_path).expanduser().resolve()
    with config_path.open(encoding="utf-8") as stream:
        try:
            config = yaml.safe_load(stream)
        except yaml.YAMLError as exc:
            raise ValueError(f"Ungültiges YAML in {config_path}: {exc}") from exc

    if not isinstance(config, dict) or not isinstance(config.get("scenes"), list):
        raise ValueError("Die YAML-Datei muss eine Liste unter 'scenes' enthalten.")
    if not config["scenes"]:
        raise ValueError("Die Szenenliste darf nicht leer sein.")

    scenes: dict[str, Scene] = {}
    for entry in config["scenes"]:
        if not isinstance(entry, dict) or set(entry) != {
            "alias",
            "description",
            "paths",
        }:
            raise ValueError(
                "Jede Szene benötigt genau 'alias', 'description' und 'paths'."
            )
        for field in ("alias", "description"):
            if not isinstance(entry[field], str) or not entry[field].strip():
                raise ValueError(f"'{field}' muss ein nicht leerer String sein.")

        scene_alias = entry["alias"]
        if scene_alias in scenes:
            raise ValueError(f"Doppelter Szenenalias: {scene_alias!r}")

        raw_paths = entry["paths"]
        if not isinstance(raw_paths, list) or not raw_paths:
            raise ValueError(
                f"Szene {scene_alias!r}: 'paths' muss eine nicht leere Liste sein."
            )

        paths = []
        for raw_path in raw_paths:
            if not isinstance(raw_path, str) or not raw_path.strip():
                raise ValueError(
                    f"Szene {scene_alias!r}: Jeder Pfad muss ein String sein."
                )
            path = Path(raw_path).expanduser()
            if not path.is_absolute():
                path = config_path.parent / path
            path = path.resolve()
            if path.suffix.lower() != ".mcap":
                raise ValueError(f"Szene {scene_alias!r}: Keine MCAP-Datei: {path}")
            if path in paths:
                raise ValueError(f"Szene {scene_alias!r}: Doppelter Dateipfad: {path}")
            paths.append(path)
        scenes[scene_alias] = Scene(scene_alias, entry["description"], tuple(paths))

    if alias not in scenes:
        raise KeyError(f"Unbekannte Szene {alias!r}. Verfügbar: {', '.join(scenes)}")
    scene = scenes[alias]
    missing = [str(path) for path in scene.paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Szenendateien fehlen oder sind keine Dateien:\n" + "\n".join(missing)
        )
    if description:
        print(f"{scene.alias}: {scene.description}")
    return scene
