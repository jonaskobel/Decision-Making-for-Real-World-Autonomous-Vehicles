"""Readable event timestamps, durations and per-anchor trigger diagnostics."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scenes.io.scene_loader import parse_time
from scenes.output.events import event_record, format_event_time
from scenes.output.writer import SampleWriter
from scenes.types import EpisodeEvent, TriggerResult


class EventOutputTests(unittest.TestCase):
    def test_local_timestamp_truncates_to_milliseconds(self):
        timestamp = parse_time("2025-09-09T11:00:47.700999999+02:00")
        self.assertEqual(format_event_time(timestamp), "2025-09-09 11:00:47.700")
        self.assertEqual(format_event_time(0), "1970-01-01 01:00:00.000")

    def test_failed_event_reports_inactive_and_unknown_rules(self):
        result = TriggerResult(
            "group",
            "false",
            ("car",),
            {
                "stopped": {"status": "false", "anchors": []},
                "queue": {"status": "true", "anchors": ["car"]},
                "geometry": {"status": "unknown"},
            },
        )
        record = event_record(
            EpisodeEvent("cancelled", "group:car", 0, 4_680_220_123, result)
        )
        self.assertEqual(record["duration_ms"], 4680.220123)
        self.assertEqual(record["outcome"], "failed")
        self.assertEqual(record["active_triggers"], ["group.queue"])
        self.assertEqual(record["inactive_triggers"], ["group.stopped"])
        self.assertEqual(record["unknown_triggers"], ["group.geometry"])
        self.assertNotIn("start_ns", record)
        self.assertNotIn("time_ns", record)

    def test_nested_rule_true_for_another_anchor_is_inactive(self):
        result = TriggerResult(
            "group",
            "true",
            ("old_car",),
            {
                "nested": {
                    "status": "true",
                    "anchors": ["other_car"],
                    "stopped": {"status": "true", "anchors": ["other_car"]},
                },
            },
        )
        record = event_record(EpisodeEvent("cancelled", "group:old_car", 0, 1, result))
        self.assertEqual(record["inactive_triggers"], ["group.nested.stopped"])

    def test_confirmed_event_is_written_as_jsonl(self):
        result = TriggerResult("stopped", "true", ("car",))
        record = event_record(
            EpisodeEvent("confirmed", "stopped:car", 0, 5_000_000_000, result)
        )
        with TemporaryDirectory() as directory:
            target = SampleWriter(Path(directory)).write_events([record])
            written = json.loads(target.read_text())
        self.assertEqual(written["duration_ms"], 5000)
        self.assertEqual(written["outcome"], "confirmed")
        self.assertEqual(written["active_triggers"], ["stopped"])
