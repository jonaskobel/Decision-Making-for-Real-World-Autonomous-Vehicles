"""Protect label validity and exact temporal adjacency used by the exploration."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd
import yaml

from periodic_sample_exploration import (
    _annotation,
    _series_inventory,
    adjacent_label_pairs,
    load_periodic_dataset,
)
from llm_pipeline_old.prompting.loaders import ActionSetLoader

ROOT = Path(__file__).resolve().parents[2]


class PeriodicExplorationTests(unittest.TestCase):
    """Use synthetic labels and epoch nanoseconds, never write actual samples."""

    def rows(self, times, actions, *, series="export/scene", interval=2_000_000_000):
        """Build independent minimal sample rows for adjacency checks."""
        return pd.DataFrame(
            [
                dict(
                    series_key=series,
                    scene_id="scene",
                    sample_id=f"s{i}",
                    decision_time_ns=time,
                    interval_ns=interval,
                    action=action,
                    ground_truth_status="complete" if action else "missing",
                )
                for i, (time, action) in enumerate(zip(times, actions))
            ]
        )

    def test_epoch_nanoseconds_and_one_nanosecond_off_grid(self):
        """A one-nanosecond slot error must not disappear in float epoch times."""
        start = 1_757_406_951_191_714_524
        frame = self.rows(
            [start, start + 2_000_000_000, start + 4_000_000_001],
            ["WAIT", "STOP", "CONTINUE_ROUTE"],
        )
        result = adjacent_label_pairs(frame.iloc[::-1])
        self.assertEqual(result["sample_id"].tolist(), ["s1"])
        self.assertEqual(result["previous_action"].tolist(), ["WAIT"])
        self.assertEqual(result["delta_s"].tolist(), [2.0])

    def test_missing_and_invalid_labels_cannot_be_bridged(self):
        """Dropping unlabelled rows first would incorrectly invent transitions."""
        frame = self.rows(
            [0, 2_000_000_000, 4_000_000_000, 6_000_000_000],
            ["WAIT", None, "STOP", "CONTINUE_ROUTE"],
        )
        result = adjacent_label_pairs(frame)
        self.assertEqual(result["sample_id"].tolist(), ["s3"])
        frame.loc[2, "ground_truth_status"] = "invalid"
        self.assertTrue(adjacent_label_pairs(frame).empty)

    def test_series_boundaries_gaps_and_duplicate_times(self):
        """Repeated scene names across exports never share adjacent pairs."""
        a = self.rows([0, 4_000_000_000], ["WAIT", "STOP"], series="a/scene")
        b = self.rows(
            [2_000_000_000, 4_000_000_000, 4_000_000_000],
            ["CONTINUE_ROUTE", "WAIT", "STOP"],
            series="b/scene",
        )
        self.assertTrue(adjacent_label_pairs(pd.concat([a, b])).empty)

    def test_self_transitions_and_empty_output_schema(self):
        """A stable label contributes a self-pair, while empty results keep columns."""
        frame = self.rows([0, 2_000_000_000], ["WAIT", "WAIT"])
        result = adjacent_label_pairs(frame)
        self.assertFalse(result.iloc[0]["is_change"])
        self.assertIn("previous_action", adjacent_label_pairs(frame.iloc[:0]).columns)

    def test_annotations_validate_identity_and_preserve_bytes(self):
        """A named valid action alone cannot turn a draft or incompatible label complete."""
        action_set = ActionSetLoader(ROOT / "experiments/actions").load(
            "readable_actions_v1"
        )
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.assertEqual(
                _annotation(directory, "sample_x", action_set)["ground_truth_status"],
                "missing",
            )
            document = dict(
                schema_version="1.0",
                sample_id="sample_x",
                action_set=action_set.reference,
                status="complete",
                description="Synthetic reference",
                expected={"action": "WAIT"},
            )
            path = directory / "ground_truth.yaml"
            for status, identity, action, expected in [
                ("complete", "sample_x", "WAIT", "complete"),
                ("draft", "sample_x", "WAIT", "draft"),
                ("complete", "other_sample", "WAIT", "incompatible"),
                ("complete", "sample_x", "UNKNOWN_ACTION", "invalid"),
            ]:
                with self.subTest(expected=expected):
                    document.update(
                        status=status, sample_id=identity, expected={"action": action}
                    )
                    path.write_text(yaml.safe_dump(document), encoding="utf-8")
                    before = path.read_bytes()
                    result = _annotation(directory, "sample_x", action_set)
                    self.assertEqual(result["ground_truth_status"], expected)
                    self.assertEqual(
                        result["action"], "WAIT" if expected == "complete" else None
                    )
                    self.assertEqual(before, path.read_bytes())

    def test_malformed_yaml_is_diagnostic_not_a_fabricated_label(self):
        """One unreadable label does not masquerade as missing or valid WAIT."""
        action_set = ActionSetLoader(ROOT / "experiments/actions").load(
            "readable_actions_v1"
        )
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            path = directory / "ground_truth.yaml"
            path.write_text("expected: [unclosed", encoding="utf-8")
            result = _annotation(directory, "sample_x", action_set)
            self.assertEqual(result["ground_truth_status"], "invalid")
            self.assertIsNone(result["action"])
            self.assertTrue(result["label_errors"])

    def test_no_trigger_inventory_preserves_unknown_and_exact_epoch_ns(self):
        """Unknown anchor times must not round known epoch nanoseconds via float."""
        import json

        start = 1_757_406_951_191_714_524
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, anchor in [("scene1", start), ("scene2", None)]:
                directory = root / "export" / name
                directory.mkdir(parents=True)
                document = dict(
                    scene_id=name,
                    interval_ns=2_000_000_000,
                    samples=[],
                    status="no_trigger",
                    origin={"anchor_time_ns": anchor},
                )
                (directory / "series.json").write_text(
                    json.dumps(document), encoding="utf-8"
                )
            rows = _series_inventory(root)
            self.assertEqual(rows[0][2]["anchor_time_ns"], start)
            self.assertIsNone(rows[1][2]["anchor_time_ns"])

    def test_scoped_empty_series_ignores_broken_foreign_export(self):
        """Selecting a healthy no-trigger series must not open another scene's JSON."""
        import json

        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            healthy, broken = root / "export/healthy", root / "export/broken"
            healthy.mkdir(parents=True)
            broken.mkdir(parents=True)
            (healthy / "series.json").write_text(
                json.dumps(
                    dict(
                        scene_id="healthy",
                        interval_ns=2_000_000_000,
                        samples=[],
                        status="no_trigger",
                        origin={},
                    )
                ),
                encoding="utf-8",
            )
            (broken / "series.json").write_text("{broken", encoding="utf-8")
            tables = load_periodic_dataset(
                root,
                ROOT / "experiments/actions/readable_actions_v1.yaml",
                read_object_plots=False,
                series_keys={"export/healthy"},
            )
            self.assertEqual(tables["series"]["scene_id"].tolist(), ["healthy"])
            self.assertTrue(tables["samples"].empty)
            with self.assertRaises(ValueError):
                load_periodic_dataset(
                    root, ROOT / "experiments/actions/readable_actions_v1.yaml"
                )
            with self.assertRaisesRegex(ValueError, "Unknown series keys"):
                _series_inventory(root, {"export/missing"})


if __name__ == "__main__":
    unittest.main()
