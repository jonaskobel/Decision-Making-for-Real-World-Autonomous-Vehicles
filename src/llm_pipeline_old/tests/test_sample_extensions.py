"""Keep existing prompts and saved samples compatible with additive context."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from llm_pipeline_old.config import VariantConfig, load_config
from llm_pipeline_old.prompting.builder import PromptBuilder
from llm_pipeline_old.prompting.manager import TemplateManager
from llm_pipeline_old.sample_loader import SampleLoader
from llm_pipeline_old.types import LoadedSample, Template
from llm_pipeline_old.writer import ExperimentWriter
from scenes import PipelineConfig, SampleWriter, ScenePipeline, SceneSource
from scenes.extraction.registry import ExtractorRegistry
from scenes.tests.fixtures import SyntheticExtractor, camera_message, recording
from scenes.tests.test_timestamp_sampling import ControlledReader
from scenes.types import SampleData

RESOURCES = Path(__file__).resolve().parents[3] / "experiments"
ORIGIN = 10_000_000_000
EXTENSION_MARKER = "EXPERIMENT_ONLY_CONTEXT_NEVER_IN_LEGACY_PROMPT"


def render_extension_probe(sample, actions, system):
    """Expose experimental data only through an explicitly opted-in template."""
    return json.dumps(sample.extensions, sort_keys=True)


class ExtensionPromptCompatibilityTests(unittest.TestCase):
    """Compare exact existing template text with and without extra saved facts."""

    def setUp(self):
        """Construct an ordinary scene and a lazy front image reference."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        image = self.directory / "camera.jpg"
        Image.new("RGB", (2, 2), (20, 40, 60)).save(image)
        scene = {
            "decision_time_ns": "1000000000",
            "analysis": {"corridor_source": "planned_trajectory"},
            "ego": {"speed_mps": 0.0, "gear": "DRIVE"},
            "ego_waiting": {
                "time_waiting_in_seconds": 3.0,
                "causal_relationship": "not_established",
            },
            "route": {"direction": None, "number_of_total_lanes": None},
            "left_lane": {"same_direction": None, "legal_for_ego": None},
            "traffic_signal": {"state": None, "associated_with_ego": False},
            "intersection": {"present": None},
            "objects": [
                {
                    "id": "O7",
                    "class": "CAR",
                    "blocks_ego_corridor": True,
                    "relative_position_m": {"forward": 8.0, "left": 0.0},
                    "speed_mps": 0.0,
                }
            ],
        }
        self.sample = LoadedSample(
            "synthetic",
            self.directory,
            SampleData(scene, {"status": "available"}, {"excluded_uncertain_count": 0}),
            image,
            {"sample_id": "synthetic"},
        )

    def enriched_sample(self):
        """Add facts that must stay outside every current default template."""
        data = replace(
            self.sample.data,
            extensions={
                "schema_version": "1.0",
                "experimental_note": EXTENSION_MARKER,
                "history": {"snapshots": []},
            },
        )
        return replace(self.sample, data=data)

    def test_empty_extensions_keep_exact_legacy_serialization(self):
        """Old constructors still produce the original public payload shape."""
        data = self.sample.data
        expected = {
            "schema_version": "1.0",
            "scene": dict(data.scene),
            "camera": dict(data.camera),
            "quality": dict(data.quality),
        }
        self.assertEqual(data.to_dict(), expected)
        self.assertEqual(data.to_dict(include_extensions=False), expected)
        self.assertNotIn("extensions", data.to_dict())

    def test_extension_serialization_preserves_the_legacy_projection(self):
        """The opt-out projection and old accessors still expose the same facts."""
        enriched = self.enriched_sample().data
        self.assertEqual(
            enriched.to_dict(include_extensions=False), self.sample.data.to_dict()
        )
        self.assertEqual(enriched.object_ids, self.sample.data.object_ids)
        self.assertEqual(enriched.objects, self.sample.data.objects)
        saved = enriched.to_dict()
        self.assertEqual(saved["extensions"]["experimental_note"], EXTENSION_MARKER)
        saved["extensions"]["history"]["snapshots"].append({"bad": "mutation"})
        self.assertEqual(enriched.extensions["history"]["snapshots"], [])

    def test_all_current_prompts_are_exactly_unchanged_by_extensions(self):
        """Both textual content and response contracts are controlled factors."""
        builder = PromptBuilder(RESOURCES)
        enriched = self.enriched_sample()
        before = deepcopy(enriched.data.to_dict())
        for filename in (
            "baseline.yaml",
            "scene_labels_v2.yaml",
            "scene_labels_v3.yaml",
        ):
            config = load_config(RESOURCES / "configs" / filename)
            for variant in config.variants:
                with self.subTest(config=filename, variant=variant.id):
                    original = builder.build(self.sample, variant)
                    extended = builder.build(enriched, variant)
                    self.assertEqual(extended.text, original.text)
                    self.assertEqual(extended.response_schema, original.response_schema)
                    self.assertEqual(extended.image, original.image)
                    self.assertNotIn(EXTENSION_MARKER, extended.text)
        self.assertEqual(enriched.data.to_dict(), before)

    def test_future_template_can_explicitly_opt_in_to_saved_extensions(self):
        """Storage enrichment is usable later without changing default prompts."""
        manager = TemplateManager(
            (
                Template(
                    "extension_probe_v1",
                    render_extension_probe,
                    include_extensions=True,
                ),
            )
        )
        builder = PromptBuilder(RESOURCES, manager)
        variant = VariantConfig(
            "extension_probe",
            "extension_probe_v1",
            "semantic_advisor_v1",
            "semantic_maneuvers_v1",
        )
        prompt = builder.build(self.enriched_sample(), variant)
        self.assertIn(EXTENSION_MARKER, prompt.text)


class ExtendedSampleLoadingTests(unittest.TestCase):
    """Exercise actual writer/loader round trips including optional side files."""

    def setUp(self):
        """Build fresh synthetic source provenance and a complete front sample."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = self.root / "fixture.mcap"
        source.write_bytes(b"synthetic provenance")
        self.source = SceneSource("loader-fixture", (source,))
        self.config = PipelineConfig(require_camera=True)

    def create_sample(self):
        """Use real sampling while replacing only the MCAP reader."""
        target = ORIGIN + 1_000_000_000
        messages = list(recording(1, self.config.camera_topic))
        messages.append(
            camera_message(target, self.config.side_camera_topics["front_left"])
        )
        messages.sort(key=lambda message: message.received_ns)
        pipeline = ScenePipeline(
            self.config,
            ExtractorRegistry((SyntheticExtractor(),)),
            plots=False,
        )
        with patch(
            "scene_pipeline.pipeline.BagReader",
            side_effect=lambda source: ControlledReader(source, messages),
        ):
            return pipeline.sample_at(self.source, timestamp_ns=target)

    def test_new_export_round_trips_extensions_and_additional_image_paths(self):
        """A loaded sample retains full data but keeps the legacy front accessor."""
        sample = self.create_sample()
        directory = SampleWriter(self.root / "out").write(sample)
        loaded = SampleLoader().load(directory)
        self.assertEqual(
            loaded.data.to_dict(), json.loads(json.dumps(sample.data.to_dict()))
        )
        self.assertEqual(loaded.data.scene, json.loads(json.dumps(sample.data.scene)))
        self.assertEqual(loaded.image, directory.resolve() / "camera.jpg")
        self.assertEqual(
            loaded.images["front_left"], directory.resolve() / "camera_front_left.jpg"
        )
        self.assertEqual(loaded.images["front"], loaded.image)
        variant = load_config(RESOURCES / "configs/baseline.yaml").variants[0]
        prompt = PromptBuilder(RESOURCES).build(loaded, variant)
        self.assertEqual(prompt.image, loaded.image)
        self.assertNotIn("camera_front_left.jpg", prompt.text)

    def test_old_export_without_extensions_still_loads(self):
        """Existing scene/manifest/sample_data files remain valid without migration."""
        sample = self.create_sample()
        directory = SampleWriter(self.root / "old").write(sample)
        legacy = sample.data.to_dict(include_extensions=False)
        (directory / "sample_data.json").write_text(
            json.dumps(legacy), encoding="utf-8"
        )
        manifest_path = directory / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest.pop("camera_views", None)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        loaded = SampleLoader().load(directory)
        self.assertEqual(loaded.data.to_dict(), json.loads(json.dumps(legacy)))
        self.assertEqual(loaded.data.object_ids, sample.data.object_ids)
        self.assertEqual(loaded.image, directory.resolve() / "camera.jpg")

    def test_referenced_missing_side_image_is_reported(self):
        """Claimed available side data cannot silently disappear after export."""
        sample = self.create_sample()
        directory = SampleWriter(self.root / "broken").write(sample)
        (directory / "camera_front_left.jpg").unlink()
        with self.assertRaises(ValueError):
            SampleLoader().load(directory)

    def test_side_artifacts_freeze_without_changing_the_model_image(self):
        """Prepared runs retain side data while existing prompts use camera.jpg only."""
        sample = self.create_sample()
        directory = SampleWriter(self.root / "frozen").write(sample)
        loaded = SampleLoader().load(directory)
        config = load_config(RESOURCES / "configs/baseline.yaml")
        prompt = PromptBuilder(RESOURCES).build(loaded, config.variants[0])
        root, saved = ExperimentWriter().prepare(
            loaded, (prompt,), config, "with_context"
        )
        self.assertEqual(
            (root / "camera_front_left.jpg").read_bytes(),
            loaded.images["front_left"].read_bytes(),
        )
        self.assertEqual(saved[0].image, root / "camera.jpg")
        self.assertEqual(saved[0].text, prompt.text)

    def test_frozen_side_image_cannot_use_an_external_filename(self):
        """Public LoadedSample callers cannot turn metadata into a path traversal."""
        sample = self.create_sample()
        directory = SampleWriter(self.root / "unsafe").write(sample)
        loaded = SampleLoader().load(directory)
        extensions = deepcopy(loaded.data.extensions)
        extensions["cameras"]["front_left"]["file"] = "../../ground_truth.yaml"
        unsafe = replace(loaded, data=replace(loaded.data, extensions=extensions))
        root = self.root / "new-run"
        root.mkdir()
        with self.assertRaises(ValueError):
            ExperimentWriter.prepare_side_images(unsafe, root)
        self.assertEqual(list(root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
