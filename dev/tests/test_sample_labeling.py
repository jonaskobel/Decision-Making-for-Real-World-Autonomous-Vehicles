"""Check sample traversal and manual-reference persistence without real data writes."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from dev.sample_labeling import ACTION_CODES, LabelingSession, NotebookLabeler
from llm_pipeline_old.types import PreparedPrompt
from llm_pipeline_old.validation import ground_truth_status

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ACTION_FILE = PROJECT_ROOT / "experiments/actions/readable_actions_v1.yaml"


class SampleLabelingTests(unittest.TestCase):
    """Verify labels, resume and data preservation through the public session API."""

    def setUp(self):
        """Use a fresh small export for every behavior test."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "periodic"
        self.root.mkdir()

    def sample(self, scene="scene2", timestamp=20, *, run="run1", name=None):
        """Create the completed-export marker and minimal timing/identity data."""
        sample_id = name or f"sample_{timestamp}"
        directory = self.root / run / scene / sample_id
        directory.mkdir(parents=True)
        (directory / "scene.json").write_text(
            json.dumps({"decision_time_ns": str(timestamp)}), encoding="utf-8"
        )
        (directory / "manifest.json").write_text(
            json.dumps({"sample_id": sample_id, "scene_id": scene}), encoding="utf-8"
        )
        return directory

    def annotation(self, directory, *, status="draft", action=None):
        """Write a version-correct reference fixture and return its mapping."""
        document = {
            "schema_version": "1.0",
            "sample_id": directory.name,
            "action_set": "readable_actions_v1",
            "status": status,
            "description": "Test situation" if status == "complete" else "",
            "expected": {"action": action},
        }
        self.write_annotation(directory, document)
        return document

    def write_annotation(self, directory, document):
        """Save fixture YAML, independent of the production persistence path."""
        (directory / "ground_truth.yaml").write_text(
            yaml.safe_dump(document, sort_keys=False), encoding="utf-8"
        )

    def session(self):
        """Open a session using the project's actual five-action contract."""
        return LabelingSession(self.root, ACTION_FILE)

    def assert_valid_reference(self, document, sample_id):
        """Use the downstream validator to establish model-comparison compatibility."""
        schema = yaml.safe_load(ACTION_FILE.read_text(encoding="utf-8"))[
            "response_schema"
        ]
        prompt = PreparedPrompt(
            sample_id=sample_id,
            variant_id="test",
            text="",
            image=None,
            response_schema=schema,
            provenance={"action_set": "readable_actions_v1"},
        )
        self.assertEqual(ground_truth_status(document, prompt), ("complete", []))

    def test_natural_scene_order_then_numeric_time_each_directory_once(self):
        """Hash directory names and nanosecond strings must not control chronology."""
        later_scene = self.sample("scene10", 1)
        later_time = self.sample("scene2", 100, name="sample_aaa")
        earlier_time = self.sample("scene2", 20, name="sample_zzz")
        session = self.session()
        self.assertEqual(
            [sample.directory for sample in session.samples],
            [earlier_time, later_time, later_scene],
        )
        self.assertEqual([s.decision_time_ns for s in session.samples], [20, 100, 1])
        self.assertTrue(
            all(isinstance(s.decision_time_ns, int) for s in session.samples)
        )
        self.assertEqual(len({s.directory for s in session.samples}), 3)

    def test_nanosecond_precision_survives_indexing(self):
        """Adjacent epoch nanoseconds remain distinct above float integer precision."""
        timestamp = 1_783_076_158_088_665_244
        later = self.sample(timestamp=timestamp + 1, name="sample_aaa")
        earlier = self.sample(timestamp=timestamp, name="sample_zzz")
        session = self.session()
        self.assertEqual([s.directory for s in session.samples], [earlier, later])
        self.assertEqual(
            [s.decision_time_ns for s in session.samples], [timestamp, timestamp + 1]
        )

    def test_export_copies_remain_distinct_and_llm_run_copies_are_excluded(self):
        """Independent exports stay selectable; frozen model inputs are never labels."""
        first = self.sample(run="run1")
        second = self.sample(run="run2")
        snapshot = self.sample(run="run1/scene2/sample_20/llm_runs/frozen")
        incomplete = self.root / "run1" / "scene2" / "sample_incomplete"
        incomplete.mkdir()
        (incomplete / "scene.json").write_text('{"decision_time_ns":"3"}')
        session = self.session()
        self.assertEqual([s.directory for s in session.samples], [first, second])
        self.assertNotIn(snapshot, [s.directory for s in session.samples])

    def test_opening_and_navigation_do_not_create_or_modify_annotations(self):
        """A user can inspect every sample without implicitly choosing an action."""
        first = self.sample(timestamp=10)
        second = self.sample(timestamp=20)
        self.annotation(first)
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        session = self.session()
        session.read_annotation(session.current)
        session.move(1)
        self.assertEqual(session.current.directory, second)
        session.move(-10)
        self.assertEqual(session.index, 0)
        session.move(100)
        self.assertEqual(session.index, len(session.samples))
        self.assertIsNone(session.current)
        session.first_unlabeled()
        self.assertEqual(session.index, 0)
        after = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(after, before)

    def test_each_number_saves_the_requested_action_and_validates_downstream(self):
        """The UI number is a convenience code, never the persisted action value."""
        expected_codes = {
            1: "WAIT",
            2: "CONTINUE_ROUTE",
            3: "CONSIDER_PASSING_LEFT",
            4: "CONSIDER_PASSING_RIGHT",
            5: "STOP",
        }
        self.assertEqual(ACTION_CODES, expected_codes)
        directories = [self.sample(timestamp=n) for n in range(1, 6)]
        session = self.session()
        for code, directory in zip(expected_codes, directories):
            saved = session.save(str(code))
            self.assertEqual(saved, directory / "ground_truth.yaml")
            document = yaml.safe_load(saved.read_text(encoding="utf-8"))
            self.assertEqual(document["expected"], {"action": expected_codes[code]})
            self.assert_valid_reference(document, directory.name)
        self.assertIsNone(session.current)
        self.assertEqual(session.completed_count, 5)

    def test_invalid_codes_never_save_or_advance(self):
        """Bad inputs cannot silently become an action or skip the sample."""
        directory = self.sample()
        session = self.session()
        for value in ("", "0", "6", "WAIT", "2.0", "1 2", -1):
            with self.subTest(value=value):
                with self.assertRaises((ValueError, TypeError)):
                    session.save(value)
                self.assertEqual(session.index, 0)
                self.assertFalse((directory / "ground_truth.yaml").exists())

    def test_save_preserves_metadata_and_explicit_description(self):
        """Only the manual decision fields are updated in an existing draft."""
        directory = self.sample()
        document = self.annotation(directory)
        document["reviewer"] = "existing reviewer"
        document["notes"] = {"source": "human", "confidence": None}
        self.write_annotation(directory, document)
        session = self.session()
        session.save(2, "Freie Fahrspur; Route fortsetzen.")
        saved = yaml.safe_load((directory / "ground_truth.yaml").read_text())
        self.assertEqual(saved["reviewer"], document["reviewer"])
        self.assertEqual(saved["notes"], document["notes"])
        self.assertEqual(saved["description"], "Freie Fahrspur; Route fortsetzen.")
        self.assert_valid_reference(saved, directory.name)

    def test_resume_first_incomplete_and_keep_existing_complete_labels(self):
        """A kernel restart starts at unfinished work without editing prior labels."""
        first = self.sample(timestamp=10)
        second = self.sample(timestamp=20)
        third = self.sample(timestamp=30)
        self.annotation(first, status="complete", action="WAIT")
        self.annotation(second)
        self.annotation(third, status="complete", action="STOP")
        first_bytes = (first / "ground_truth.yaml").read_bytes()
        third_bytes = (third / "ground_truth.yaml").read_bytes()
        session = self.session()
        self.assertEqual(session.current.directory, second)
        self.assertEqual(session.completed_count, 2)
        session.save(2)
        resumed = self.session()
        self.assertIsNone(resumed.current)
        self.assertEqual(resumed.completed_count, 3)
        self.assertEqual((first / "ground_truth.yaml").read_bytes(), first_bytes)
        self.assertEqual((third / "ground_truth.yaml").read_bytes(), third_bytes)

    def test_draft_with_an_action_is_still_unfinished(self):
        """A draft action cannot be mistaken for a validated completed reference."""
        directory = self.sample()
        self.annotation(directory, action="WAIT")
        session = self.session()
        self.assertEqual(session.completed_count, 0)
        self.assertEqual(session.current.directory, directory)
        self.assertFalse(session.is_complete(session.current))

    def test_invalid_complete_reference_is_not_counted_as_finished(self):
        """A status flag alone cannot hide an invalid decision during resume."""
        directory = self.sample()
        self.annotation(directory, status="complete", action="UNSUPPORTED_ACTION")
        session = self.session()
        self.assertEqual(session.completed_count, 0)
        self.assertEqual(session.current.directory, directory)
        self.assertFalse(session.is_complete(session.current))

    def test_label_correction_keeps_exact_prior_yaml_bytes(self):
        """Returning to a completed sample permits a traceable correction."""
        directory = self.sample()
        self.annotation(directory, status="complete", action="WAIT")
        original = (
            directory / "ground_truth.yaml"
        ).read_bytes() + b"# Existing comment\n"
        (directory / "ground_truth.yaml").write_bytes(original)
        session = self.session()
        session.move(-1)
        self.assertEqual(session.current.directory, directory)
        session.save(5, "Korrigierte Referenz")
        saved = yaml.safe_load((directory / "ground_truth.yaml").read_text())
        self.assertEqual(saved["expected"]["action"], "STOP")
        backups = list((directory / "ground_truth_history").glob("*.yaml"))
        self.assertTrue(backups)
        self.assertIn(original, [p.read_bytes() for p in backups])

    def test_external_edit_after_display_is_not_overwritten(self):
        """A second annotator's newer file must survive a stale form submission."""
        directory = self.sample()
        self.annotation(directory)
        session = self.session()
        session.read_annotation(session.current)
        changed = self.annotation(directory, status="complete", action="STOP")
        changed["description"] = "External edit"
        self.write_annotation(directory, changed)
        external_bytes = (directory / "ground_truth.yaml").read_bytes()
        with self.assertRaises((ValueError, RuntimeError)):
            session.save(1)
        self.assertEqual((directory / "ground_truth.yaml").read_bytes(), external_bytes)
        self.assertEqual(session.index, 0)

    def test_external_file_created_after_display_is_not_overwritten(self):
        """Creation of a previously missing reference is also a concurrent edit."""
        directory = self.sample()
        session = self.session()
        session.read_annotation(session.current)
        self.annotation(directory, status="complete", action="STOP")
        external_bytes = (directory / "ground_truth.yaml").read_bytes()
        with self.assertRaises((ValueError, RuntimeError)):
            session.save(1)
        self.assertEqual((directory / "ground_truth.yaml").read_bytes(), external_bytes)
        self.assertEqual(session.index, 0)

    def test_foreign_identity_or_action_contract_is_preserved(self):
        """An existing unrelated reference cannot be relabeled into this contract."""
        directory = self.sample()
        original = self.annotation(directory)
        for key, value in (
            ("sample_id", "another_sample"),
            ("action_set", "compact_actions_v2"),
        ):
            with self.subTest(field=key):
                foreign = deepcopy(original)
                foreign[key] = value
                self.write_annotation(directory, foreign)
                before = (directory / "ground_truth.yaml").read_bytes()
                with self.assertRaises(ValueError):
                    session = self.session()
                    session.save(1)
                self.assertEqual((directory / "ground_truth.yaml").read_bytes(), before)

    def test_malformed_yaml_cannot_be_overwritten(self):
        """Invalid stored documents require inspection, not an implicit repair."""
        directory = self.sample()
        for content in (b"expected: [\n", b"- not\n- a mapping\n"):
            with self.subTest(content=content):
                (directory / "ground_truth.yaml").write_bytes(content)
                with self.assertRaises((ValueError, yaml.YAMLError)):
                    session = self.session()
                    session.save(1)
                self.assertEqual(
                    (directory / "ground_truth.yaml").read_bytes(), content
                )

    def test_backup_failure_keeps_annotation_and_current_position(self):
        """A filesystem failure must not lose the old label or consume a sample."""
        directory = self.sample()
        self.annotation(directory, status="complete", action="WAIT")
        session = self.session()
        session.move(-1)
        original = (directory / "ground_truth.yaml").read_bytes()
        (directory / "ground_truth_history").write_text("Not a directory")
        with self.assertRaises(OSError):
            session.save(5)
        self.assertEqual(session.index, 0)
        self.assertEqual((directory / "ground_truth.yaml").read_bytes(), original)

    def test_save_leaves_source_files_and_frozen_run_references_unchanged(self):
        """The only writable annotation is the current sample's own reference."""
        directory = self.sample()
        self.annotation(directory)
        snapshot = directory / "llm_runs" / "frozen"
        snapshot.mkdir(parents=True)
        frozen_truth = snapshot / "ground_truth.yaml"
        frozen_truth.write_text("status: draft\n# Immutable snapshot\n")
        protected = [
            directory / "scene.json",
            directory / "manifest.json",
            frozen_truth,
        ]
        originals = {p: p.read_bytes() for p in protected}
        session = self.session()
        session.save(1)
        self.assertEqual({p: p.read_bytes() for p in protected}, originals)

    def test_queued_old_action_button_cannot_label_unseen_next_sample(self):
        """Two queued clicks from the first view cannot consume two samples."""
        first = self.sample(timestamp=10)
        second = self.sample(timestamp=20)
        ui = NotebookLabeler(self.session())
        self.addCleanup(ui.widget.close)
        old_button = ui.action_row.children[0]
        old_button.click()
        first_truth = first / "ground_truth.yaml"
        self.assertEqual(
            yaml.safe_load(first_truth.read_text())["expected"]["action"], "WAIT"
        )
        original = first_truth.read_bytes()
        old_button.click()
        self.assertEqual(ui.session.current.directory, second)
        self.assertEqual(ui.session.index, 1)
        self.assertFalse((second / "ground_truth.yaml").exists())
        self.assertEqual(first_truth.read_bytes(), original)

    def test_render_failure_clears_old_media_and_blocks_new_sample_save(self):
        """A corrupt next plot must leave navigation available but labeling locked."""
        first = self.sample(timestamp=10)
        second = self.sample(timestamp=20)
        (first / "camera.jpg").write_bytes(b"first-camera-fixture")
        for name in ("scene_relevant.html", "scene_all.html"):
            (first / name).write_text(
                "<html>First sample plot</html>", encoding="utf-8"
            )
        (second / "scene_relevant.html").write_text("<html>Second relevant plot</html>")
        (second / "scene_all.html").write_bytes(b"\xff")
        ui = NotebookLabeler(self.session())
        self.addCleanup(ui.widget.close)
        self.assertTrue(ui.camera.value)
        self.assertTrue(all(plot.value for plot in ui.plots))
        self.assertTrue(all(not control.disabled for control in ui.controls))
        ui._save_code(1)
        self.assertTrue((first / "ground_truth.yaml").exists())
        self.assertEqual(ui.session.current.directory, second)
        self.assertTrue(all(control.disabled for control in ui.controls))
        self.assertTrue(all(button.disabled for button in ui.action_row.children))
        self.assertFalse(ui.camera.value)
        self.assertTrue(all(plot.value == "" for plot in ui.plots))
        self.assertIn("Ansicht nicht vollständig geladen", ui.message.value)
        ui._save_code(2)
        self.assertFalse((second / "ground_truth.yaml").exists())
        self.assertEqual(ui.session.index, 1)

    def test_corrected_action_refreshes_generated_description_with_empty_note(self):
        """An automatically described WAIT label cannot survive a correction to STOP."""
        directory = self.sample()
        ui = NotebookLabeler(self.session())
        self.addCleanup(ui.widget.close)
        self.assertEqual(ui.description.value, "")
        ui._save_code(1)
        document = yaml.safe_load((directory / "ground_truth.yaml").read_text())
        self.assertIn("WAIT", document["description"])
        ui._navigate(-1)
        self.assertEqual(ui.description.value, "")
        ui._save_code(5)
        corrected = yaml.safe_load((directory / "ground_truth.yaml").read_text())
        self.assertEqual(corrected["expected"]["action"], "STOP")
        self.assertIn("STOP", corrected["description"])
        self.assertNotIn("WAIT", corrected["description"])
        self.assert_valid_reference(corrected, directory.name)

    def test_empty_dataset_fails_explicitly(self):
        """An incorrect source path cannot appear as a successfully labeled corpus."""
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.session()


if __name__ == "__main__":
    unittest.main()
