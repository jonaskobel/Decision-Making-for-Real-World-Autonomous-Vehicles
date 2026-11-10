"""Manual time parsing, command-line compatibility and bounds validation."""

import argparse
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scene_pipeline.__main__ import parser, configure
from scene_pipeline.cli import add_timestamp_argument
from scene_pipeline.config import PipelineConfig
from scene_pipeline.io.scene_loader import parse_time
from scene_pipeline.io.timestamps import parse_manual_timestamp
from scene_pipeline.types import TimeFrame
from scene_pipeline.extraction.registry import ExtractorRegistry
from scene_pipeline.tests.fixtures import SyntheticExtractor, recording
from scene_pipeline.types import SceneSource


class ManualTimestampTests(unittest.TestCase):
    """Check local wall time, explicit offsets and all supported flag spellings."""

    def test_local_ampm_and_iso_preserve_nanoseconds(self):
        """User wall times and ISO times resolve to the same exact UTC instant."""
        expected = parse_time("2026-06-17T08:07:07.291123456Z")
        for value in ("2026-06-17 10:07:07.291123456 AM",
                      "2026-06-17 10:07:07.291123456",
                      "2026-06-17T10:07:07.291123456+02:00", str(expected), expected):
            with self.subTest(value=value):
                self.assertEqual(parse_manual_timestamp(value), expected)

    def test_midnight_noon_and_winter_offset(self):
        """12 AM/PM are correct and Berlin uses winter offset when applicable."""
        for value, expected in (
            ("2026-01-17 12:07:07.291 AM", "2026-01-16T23:07:07.291Z"),
            ("2026-01-17 12:07:07.291 PM", "2026-01-17T11:07:07.291Z"),
            ("2026-06-17 10:07:07.291 pm", "2026-06-17T20:07:07.291Z"),
        ):
            with self.subTest(value=value):
                self.assertEqual(parse_manual_timestamp(value), parse_time(expected))

    def test_invalid_or_ambiguous_wall_times_are_rejected(self):
        """Typos and DST transitions do not silently select a different instant."""
        for value in ("2026-06-17 13:07:07 AM", "not a timestamp",
                      "2026-06-17 10:07:07.1234567890",
                      "2026-03-29 02:30:00", "2026-10-25 02:30:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_manual_timestamp(value)
        self.assertEqual(parse_manual_timestamp("2026-10-25T02:30:00+02:00"),
                         parse_time("2026-10-25T00:30:00Z"))

    def test_cli_supports_quoted_unquoted_and_original_spelling(self):
        """Both spellings accept the user's three tokens or one quoted argument."""
        arguments = argparse.ArgumentParser()
        add_timestamp_argument(arguments)
        expected = parse_time("2026-06-17T08:07:07.291Z")
        for option in ("--timestamp", "--timstamp"):
            for tokens in (["2026-06-17 10:07:07.291 AM"],
                           ["2026-06-17", "10:07:07.291", "AM"]):
                with self.subTest(option=option, tokens=tokens):
                    self.assertEqual(arguments.parse_args([option, *tokens]).timestamp, expected)

    def test_module_cli_passes_timestamp_into_configuration(self):
        """The module runner activates manual mode while retaining other settings."""
        arguments = parser().parse_args([
            "--scene", "fixture", "--timstamp", "2026-06-17", "10:07:07.291", "AM",
            "--observe", "3", "--no-plots",
        ])
        config = configure(arguments)
        self.assertEqual(config.manual_timestamp_ns, parse_time("2026-06-17T08:07:07.291Z"))
        self.assertEqual(config.observation_duration_s, 3)

    def test_manual_cutoff_requires_integer_ns_inside_timeframe(self):
        """Invalid manual targets fail before reading recordings."""
        config = PipelineConfig(timeframe=TimeFrame(10, 20))
        for value in (9, 20, 21, 10.5, True, "15"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replace(config, manual_timestamp_ns=value)
        self.assertEqual(replace(config, manual_timestamp_ns=10).manual_timestamp_ns, 10)


class DevRunnerTimestampTests(unittest.TestCase):
    """Exercise the main runner's manual mode using the real analysis and writer."""

    @classmethod
    def setUpClass(cls):
        """Load dev/run.py without executing its command line. Returns: None."""
        path = Path(__file__).resolve().parents[3] / "dev" / "run.py"
        spec = importlib.util.spec_from_file_location("dev_timestamp_runner", path)
        cls.runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.runner)

    def test_dev_scene_runner_exports_manual_time_and_plots(self):
        """The public runner forwards local time and retains the full export path."""
        with TemporaryDirectory() as directory:
            root = Path(directory)
            recording_path = root / "fixture.mcap"
            recording_path.write_bytes(b"fixture provenance")
            source = SceneSource("fixture", (recording_path,))
            profile = root / "profile.yml"
            profile.write_text("require_camera: false\n")
            registry = ExtractorRegistry((SyntheticExtractor(),))
            with patch("scene_pipeline.pipeline.load_scene", return_value=source), \
                    patch("scene_pipeline.pipeline.default_registry", return_value=registry), \
                    patch("scene_pipeline.pipeline.BagReader") as reader:
                reader.return_value.topics.return_value = {"/synthetic": "synthetic"}
                reader.return_value.iter_messages.return_value = recording(8, moving_after=0)
                output, = self.runner.scene_runner(
                    scene="fixture", scene_profile=profile, output_dir=root / "output",
                    timestamp="1970-01-01 01:00:15.050 AM",
                )
            manifests = list(output.glob("sample_*/manifest.json"))
            self.assertEqual(len(manifests), 1)
            manifest = json.loads(manifests[0].read_text())
            self.assertEqual(manifest["confirmation_time_ns"], "15050000000")
            self.assertEqual(manifest["trigger_group"], "manual_timestamp")
            self.assertTrue((manifests[0].parent / "scene_all.html").is_file())
            self.assertTrue((manifests[0].parent / "scene_relevant.html").is_file())
            self.assertTrue((output / "events.jsonl").is_file())

    def test_dev_runner_rejects_timestamp_for_loading_or_multiple_scenes(self):
        """A manual timestamp must select exactly one recording for export."""
        with self.assertRaisesRegex(ValueError, "requires --run-scenes"):
            self.runner.scene_runner(scene="fixture", run_scenes_pipeline=False, timestamp=15)
        with self.assertRaisesRegex(ValueError, "exactly one scene"):
            self.runner.scene_runner(scene=["a", "b"], timestamp=15)


if __name__ == "__main__":
    unittest.main()
