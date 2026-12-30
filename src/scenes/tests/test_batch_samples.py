"""Batch orchestration exports at most one real sample and continues per scene."""

from contextlib import redirect_stdout, redirect_stderr
import importlib.util
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import yaml

from scenes.extraction.registry import ExtractorRegistry
from scenes.tests.fixtures import SyntheticExtractor, recording
from scenes.tests.test_io_state import write_recording
from scenes.tests.test_timestamp_sampling import ControlledReader

SCRIPT = Path(__file__).resolve().parents[3] / "dev/create_samples.py"
spec = importlib.util.spec_from_file_location("create_samples", SCRIPT)
batch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch)


class BatchSampleTests(unittest.TestCase):
    """Test batch outcomes and its integration with the existing scene CLI."""

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.scenes = self.root / "scenes.yml"
        self.config = self.root / "config.yml"
        self.config.write_text("require_camera: false\n", encoding="utf-8")

    def arguments(self, *flags):
        return [
            "--scenes",
            str(self.scenes),
            "--config",
            str(self.config),
            "--output",
            str(self.root / "out"),
            *flags,
        ]

    def write_scenes(self, aliases):
        self.scenes.write_text(
            yaml.safe_dump(
                {
                    "scenes": [
                        {"alias": alias, "paths": "fixture.mcap"} for alias in aliases
                    ]
                }
            ),
            encoding="utf-8",
        )

    def results(self):
        return json.loads(next((self.root / "out").glob("*/results.json")).read_text())

    def test_visits_all_aliases_and_records_created_missing_and_failed(self):
        self.write_scenes(["first", "missing", "broken", "last"])
        calls = []

        def run(arguments):
            calls.append(arguments)
            alias = arguments[arguments.index("--scene") + 1]
            if alias == "broken":
                raise FileNotFoundError("missing recording")
            if alias != "missing":
                output = Path(arguments[arguments.index("--output") + 1])
                target = output / "sample_fixture"
                target.mkdir(parents=True)
                (target / "manifest.json").write_text("{}")

        with (
            patch.object(batch, "run_pipeline", side_effect=run),
            redirect_stdout(StringIO()),
            redirect_stderr(StringIO()),
        ):
            self.assertEqual(batch.main(self.arguments("--no-plots")), 1)
        self.assertEqual(
            [a[a.index("--scene") + 1] for a in calls],
            ["first", "missing", "broken", "last"],
        )
        self.assertTrue(all(a[a.index("--max-samples") + 1] == "1" for a in calls))
        self.assertTrue(all("--no-plots" in a for a in calls))
        results = self.results()
        self.assertEqual(
            [r["status"] for r in results], ["created", "no_sample", "error", "created"]
        )
        self.assertIn("FileNotFoundError", results[2]["error"])

    def test_real_cli_stops_after_first_sample_closes_reader_and_does_not_import_llm(
        self,
    ):
        self.write_scenes(["fixture"])
        write_recording(
            self.root / "fixture.mcap", [(10_000_000_000, 0), (17_000_000_000, 0)]
        )
        readers = []

        def reader(source):
            instance = ControlledReader(source, list(recording(7)))
            readers.append(instance)
            return instance

        previous_modules = set(sys.modules)
        with (
            patch("scene_pipeline.pipeline.BagReader", side_effect=reader),
            patch(
                "scene_pipeline.pipeline.default_registry",
                side_effect=lambda: ExtractorRegistry((SyntheticExtractor(),)),
            ),
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(batch.main(self.arguments("--no-plots")), 0)
        manifests = list((self.root / "out").glob("*/fixture/sample_*/manifest.json"))
        self.assertEqual(len(manifests), 1)
        self.assertTrue(manifests[0].with_name("sample_data.json").is_file())
        self.assertEqual(self.results()[0]["status"], "created")
        self.assertTrue(readers[0].closed)
        self.assertLess(readers[0].read[-1].received_ns, 17_000_000_000)
        self.assertFalse(
            any(
                m.startswith("llm_pipeline")
                for m in set(sys.modules) - previous_modules
            )
        )
        self.assertFalse(any((self.root / "out").rglob("llm_runs")))

    def test_repeated_invocations_use_distinct_runs_and_reject_unsafe_aliases(self):
        self.write_scenes(["fixture"])
        with patch.object(batch, "run_pipeline"), redirect_stdout(StringIO()):
            batch.main(self.arguments())
            batch.main(self.arguments())
        self.assertEqual(len(list((self.root / "out").glob("*/results.json"))), 2)
        self.write_scenes(["../outside"])
        with self.assertRaises(ValueError):
            batch.main(self.arguments())


if __name__ == "__main__":
    unittest.main()
