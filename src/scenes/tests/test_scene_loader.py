"""Resolve recording folders and existing file lists without opening bags."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from scenes.io.scene_loader import load_scene


class SceneLoaderTests(unittest.TestCase):
    def test_alias_directory_includes_nested_mcaps_only(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bag_dir = root / "bags"
            (bag_dir / "nested").mkdir(parents=True)
            first = bag_dir / "a.mcap"
            second = bag_dir / "nested" / "b.mcap"
            for path in (first, second, bag_dir / "metadata.yaml"):
                path.touch()
            config = root / "scenes.yml"
            config.write_text(
                yaml.safe_dump({"scenes": [{"alias": "countscen1.1", "paths": "bags"}]})
            )

            scene = load_scene("countscen1.1", config)

            self.assertEqual(scene.name, "countscen1.1")
            self.assertEqual(scene.paths, (first.resolve(), second.resolve()))
            self.assertEqual(load_scene(bag_dir).paths, scene.paths)
            self.assertEqual(load_scene([bag_dir]).paths, scene.paths)

    def test_explicit_alias_file_order_is_preserved(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("a.mcap", "b.mcap"):
                (root / name).touch()
            config = root / "scenes.yml"
            config.write_text(
                yaml.safe_dump(
                    {"scenes": [{"alias": "ordered", "paths": ["b.mcap", "a.mcap"]}]}
                )
            )
            self.assertEqual(
                load_scene("ordered", config).paths,
                ((root / "b.mcap").resolve(), (root / "a.mcap").resolve()),
            )

    def test_empty_directory_is_rejected(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "No .mcap files"):
                load_scene(Path(directory))

    def test_missing_alias_directory_is_rejected(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "scenes.yml"
            config.write_text(
                yaml.safe_dump(
                    {"scenes": [{"alias": "missing", "paths": "missing-bags"}]}
                )
            )
            with self.assertRaises(FileNotFoundError):
                load_scene("missing", config)

    def test_overlapping_sources_are_rejected(self):
        with TemporaryDirectory() as directory:
            bag = Path(directory) / "a.mcap"
            bag.touch()
            with self.assertRaisesRegex(ValueError, "duplicate paths"):
                load_scene([directory, bag])
