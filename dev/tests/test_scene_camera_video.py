"""Exercise saved-action video overlays and real MCAP-to-MP4 streaming."""

from collections import OrderedDict
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

try:
    import av
except ImportError:
    av = None
import numpy as np
import pandas as pd
from PIL import Image, ImageChops
from mcap_ros2.writer import Writer
import yaml

from scenes.types import SceneSource
from scene_camera_video import (
    OverlayEvent,
    OverlayLine,
    OverlayTimeline,
    draw_overlay,
    iter_front_camera_frames,
    write_annotated_video,
)
from scene_video_annotations import (
    VideoAnnotations,
    build_annotation_events,
    display_prediction,
    validate_recording_source,
)

TOPIC = "/front/camera/compressed"
ORIGIN = 1_757_406_951_191_714_524
BLUE, RED, NEUTRAL = (40, 130, 255), (255, 70, 70), (180, 180, 180)
MODEL_LABELS = OrderedDict([("gemma", "Gemma 4 12B"), ("qwen", "Qwen 3.5 9B")])
ACTION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["action"],
    "properties": {
        "action": {
            "type": "string",
            "enum": [
                "WAIT",
                "STOP",
                "CONTINUE_ROUTE",
                "CONSIDER_PASSING_LEFT",
                "CONSIDER_PASSING_RIGHT",
            ],
        }
    },
}
COMPRESSED_IMAGE = """std_msgs/Header header
string format
uint8[] data
================================================================================
MSG: std_msgs/Header
builtin_interfaces/Time stamp
string frame_id
================================================================================
MSG: builtin_interfaces/Time
int32 sec
uint32 nanosec
"""


def jpeg_bytes(color=(24, 29, 35), size=(640, 360)):
    """Return one synthetic compressed camera frame, never a real saved image."""
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format="JPEG", quality=95)
    return buffer.getvalue()


def camera_recording(path, records, *, add_other_topic=False):
    """Write real indexed ROS2 CompressedImage records with two exact clocks.

    records contains (received_ns, source_ns, compressed_payload) triples.
    """
    with Path(path).open("wb") as stream:
        with Writer(stream) as writer:
            schema = writer.register_msgdef(
                "sensor_msgs/msg/CompressedImage", COMPRESSED_IMAGE
            )
            for sequence, (received, source, payload) in enumerate(records):
                seconds, nanoseconds = divmod(source, 1_000_000_000)
                writer.write_message(
                    TOPIC,
                    schema,
                    {
                        "header": {
                            "stamp": {"sec": seconds, "nanosec": nanoseconds},
                            "frame_id": "front_camera",
                        },
                        "format": "jpeg",
                        "data": payload,
                    },
                    log_time=received,
                    publish_time=source,
                    sequence=sequence,
                )
            if add_other_topic:
                integer = writer.register_msgdef("std_msgs/msg/Int32", "int32 data\n")
                writer.write_message(
                    "/not_camera",
                    integer,
                    {"data": 17},
                    log_time=records[0][0],
                    publish_time=records[0][0],
                )


def model_line(lines, model):
    """Locate a model's rendered line without tying tests to cosmetic headers."""
    return next(
        line for line in lines if line.text.startswith(MODEL_LABELS[model] + ":")
    )


class OverlayBehaviorTests(unittest.TestCase):
    """Validate observable persistence, exact boundaries and current-reference colors."""

    def test_trigger_intro_never_leaks_future_answers(self):
        """Activation precedes sample-time actions and starts the requested title."""
        timeline = OverlayTimeline(
            [
                OverlayEvent(ORIGIN + 10, "ground_truth", "WAIT"),
                OverlayEvent(ORIGIN + 10, "qwen", "WAIT"),
            ],
            MODEL_LABELS,
            ORIGIN,
        )
        before = timeline.lines_at(ORIGIN - 1)
        intro = timeline.lines_at(ORIGIN)
        self.assertIn("Waiting", " ".join(line.text for line in before))
        self.assertIn("Trigger Activated", " ".join(line.text for line in intro))
        self.assertIn("Load Models", " ".join(line.text for line in intro))
        self.assertNotIn("WAIT", " ".join(line.text for line in intro))
        self.assertEqual(model_line(intro, "qwen").color, NEUTRAL)

    def test_one_nanosecond_boundary_and_no_latency_shift(self):
        """An event becomes available exactly at its recorded integer timestamp."""
        event_time = ORIGIN + 1
        timeline = OverlayTimeline(
            [
                OverlayEvent(event_time, "ground_truth", "CONTINUE_ROUTE"),
                OverlayEvent(event_time, "qwen", "CONTINUE_ROUTE"),
            ],
            MODEL_LABELS,
            ORIGIN,
        )
        self.assertNotIn(
            "CONTINUE_ROUTE", model_line(timeline.lines_at(ORIGIN), "qwen").text
        )
        after = model_line(timeline.lines_at(event_time), "qwen")
        self.assertIn("CONTINUE_ROUTE", after.text)
        self.assertEqual(after.color, BLUE)

    def test_held_model_answer_recolors_when_current_ground_truth_changes(self):
        """An old WAIT is red once the displayed reference advances to STOP."""
        timeline = OverlayTimeline(
            [
                OverlayEvent(10, "ground_truth", "WAIT"),
                OverlayEvent(10, "qwen", "WAIT"),
                OverlayEvent(15, "ground_truth", "STOP"),
                OverlayEvent(20, "qwen", "STOP"),
            ],
            MODEL_LABELS,
            0,
        )
        self.assertEqual(model_line(timeline.lines_at(14), "qwen").color, BLUE)
        held = model_line(timeline.lines_at(15), "qwen")
        self.assertIn("WAIT", held.text)
        self.assertEqual(held.color, RED)
        self.assertEqual(model_line(timeline.lines_at(20), "qwen").color, BLUE)

    def test_tracks_update_independently_and_seek_does_not_change_history(self):
        """One model's next event cannot clear another model's held action."""
        timeline = OverlayTimeline(
            [
                OverlayEvent(10, "ground_truth", "WAIT"),
                OverlayEvent(10, "qwen", "WAIT"),
                OverlayEvent(12, "gemma", "STOP"),
                OverlayEvent(30, "qwen", "STOP"),
            ],
            MODEL_LABELS,
            0,
        )
        self.assertEqual(model_line(timeline.lines_at(25), "qwen").color, BLUE)
        self.assertEqual(model_line(timeline.lines_at(25), "gemma").color, RED)
        timeline.lines_at(35)
        self.assertIn("WAIT", model_line(timeline.lines_at(11), "qwen").text)

    def test_unknown_reference_and_absent_prediction_remain_neutral(self):
        """No valid current reference cannot justify a blue or red model score."""
        timeline = OverlayTimeline(
            [
                OverlayEvent(5, "qwen", "WAIT"),
                OverlayEvent(10, "ground_truth", "WAIT"),
                OverlayEvent(15, "ground_truth", None, status="unknown"),
            ],
            MODEL_LABELS,
            0,
        )
        self.assertEqual(model_line(timeline.lines_at(7), "qwen").color, NEUTRAL)
        self.assertEqual(model_line(timeline.lines_at(10), "qwen").color, BLUE)
        self.assertEqual(model_line(timeline.lines_at(15), "qwen").color, NEUTRAL)
        self.assertEqual(model_line(timeline.lines_at(10), "gemma").color, NEUTRAL)

    def test_invalid_present_response_clears_previous_action(self):
        """An unusable new result must be visible, not mistaken for old valid WAIT."""
        timeline = OverlayTimeline(
            [
                OverlayEvent(10, "ground_truth", "WAIT"),
                OverlayEvent(10, "qwen", "WAIT"),
                OverlayEvent(20, "qwen", None, status="invalid"),
            ],
            MODEL_LABELS,
            0,
        )
        line = model_line(timeline.lines_at(20), "qwen")
        self.assertIn("INVALID OUTPUT", line.text)
        self.assertEqual(line.color, RED)

    def test_draw_overlay_is_copy_and_places_readable_colors_top_right(self):
        """Drawing creates a new image and preserves the unannotated camera bytes."""
        image = Image.new("RGB", (800, 450), (20, 25, 30))
        before = image.tobytes()
        result = draw_overlay(
            image, [OverlayLine("MATCH", BLUE), OverlayLine("WRONG", RED)]
        )
        self.assertEqual(image.tobytes(), before)
        self.assertIsNot(result, image)
        self.assertEqual(result.mode, "RGB")
        self.assertEqual(result.size, image.size)
        box = ImageChops.difference(image, result).getbbox()
        self.assertIsNotNone(box)
        self.assertGreater(box[0], 300)
        self.assertLess(box[1], 50)
        self.assertGreater(box[2], 750)
        pixels = np.asarray(result)
        self.assertGreater(int(np.all(pixels == BLUE, axis=2).sum()), 4)
        self.assertGreater(int(np.all(pixels == RED, axis=2).sum()), 4)


@unittest.skipIf(
    av is None,
    "PyAV is required for real video tests; install the project's video extra",
)
class RealCameraVideoTests(unittest.TestCase):
    """Use actual ROS2 CDR MCAPs and a real H.264 encode/decode in temporary paths."""

    def setUp(self):
        """Create a private fixture root; no original dataset file is written."""
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def scene(self, records, *, name="scene", add_other_topic=False):
        """Write one real recording and alias YAML using project scene syntax."""
        bag = self.root / (name + ".mcap")
        camera_recording(bag, records, add_other_topic=add_other_topic)
        config = self.root / (name + ".yml")
        config.write_text(
            yaml.safe_dump({"scenes": [{"alias": name, "paths": bag.name}]}),
            encoding="utf-8",
        )
        return bag, config

    def test_real_reader_merges_all_frames_and_filters_receipt_time_bounds(self):
        """The lower bound must filter BagReader's intentional pre-window context."""
        payload = jpeg_bytes()
        a = self.root / "a.mcap"
        b = self.root / "b.mcap"
        camera_recording(
            a,
            [
                (ORIGIN, ORIGIN - 5, payload),
                (ORIGIN + 200, ORIGIN + 999_000, payload),
                (ORIGIN + 500, ORIGIN + 1, payload),
            ],
            add_other_topic=True,
        )
        camera_recording(
            b,
            [
                (ORIGIN + 100, ORIGIN - 20, payload),
                (ORIGIN + 400, ORIGIN + 800, payload),
                (ORIGIN + 700, ORIGIN + 3, payload),
            ],
        )
        frames = list(
            iter_front_camera_frames(
                SceneSource("merged", (a, b)),
                TOPIC,
                start_ns=ORIGIN + 100,
                end_ns=ORIGIN + 700,
            )
        )
        self.assertEqual([f.received_ns - ORIGIN for f in frames], [100, 200, 400, 500])
        self.assertEqual([f.source_ns - ORIGIN for f in frames], [-20, 999_000, 800, 1])
        self.assertTrue(all(frame.image.mode == "RGB" for frame in frames))

    def test_real_mcap_to_h264_preserves_frame_count_nonuniform_pts_and_overlay(self):
        """No camera frame may be dropped or forced onto a uniform sample grid."""
        offsets = [0, 70_000_000, 220_000_000, 500_000_000, 900_000_000, 1_100_000_000]
        source_ages = [
            20_000_000,
            40_000_000,
            10_000_000,
            90_000_000,
            5_000_000,
            80_000_000,
        ]
        payload = jpeg_bytes()
        records = [
            (ORIGIN + offset, ORIGIN + offset - age, payload)
            for offset, age in zip(offsets, source_ages)
        ]
        bag, config = self.scene(records, add_other_topic=True)
        before = {bag: bag.read_bytes(), config: config.read_bytes()}
        output = self.root / "annotated.mp4"
        events = [
            OverlayEvent(ORIGIN, "ground_truth", "WAIT"),
            OverlayEvent(ORIGIN, "qwen", "WAIT"),
            OverlayEvent(ORIGIN, "gemma", "STOP"),
            OverlayEvent(ORIGIN + 500_000_000, "ground_truth", "CONTINUE_ROUTE"),
            OverlayEvent(ORIGIN + 500_000_000, "gemma", "CONTINUE_ROUTE"),
            OverlayEvent(ORIGIN + 900_000_000, "qwen", "CONTINUE_ROUTE"),
        ]
        report = write_annotated_video(
            "scene",
            config,
            events,
            MODEL_LABELS,
            output,
            camera_topic=TOPIC,
            trigger_ns=ORIGIN,
        )
        self.assertEqual(report["n_frames"], len(offsets))
        with av.open(str(output)) as container:
            self.assertEqual(container.streams.video[0].codec_context.name, "h264")
            frames = list(container.decode(video=0))
        self.assertEqual(len(frames), len(offsets))
        self.assertEqual((frames[0].width, frames[0].height), (640, 360))
        actual_times = [float(frame.pts * frame.time_base) for frame in frames]
        np.testing.assert_allclose(
            actual_times, np.array(offsets) / 1e9, atol=0.002, rtol=0
        )
        first, last = frames[0].to_ndarray(format="rgb24"), frames[-1].to_ndarray(
            format="rgb24"
        )

        def red_count(pixels):
            """Count red text robustly after lossy YUV420 H.264 compression."""
            values = pixels.astype(int)
            return int(
                (
                    (values[..., 0] > values[..., 1] + 35)
                    & (values[..., 0] > values[..., 2] + 60)
                    & (values[..., 0] > 110)
                ).sum()
            )

        self.assertGreater(red_count(first), 10)
        self.assertLess(red_count(last), red_count(first) // 4)
        self.assertTrue(all(path.read_bytes() == data for path, data in before.items()))

    def test_existing_output_is_never_overwritten(self):
        """A notebook rerun must not replace a previously exported video."""
        _, config = self.scene([(ORIGIN, ORIGIN, jpeg_bytes())])
        output = self.root / "existing.mp4"
        output.write_bytes(b"KEEP_EXISTING_VIDEO")
        with self.assertRaises(FileExistsError):
            write_annotated_video(
                "scene", config, [], MODEL_LABELS, output, camera_topic=TOPIC
            )
        self.assertEqual(output.read_bytes(), b"KEEP_EXISTING_VIDEO")

    def test_no_frames_does_not_leave_empty_video_or_temporary_output(self):
        """A clip outside the recording is a clear error, not a zero-frame MP4."""
        _, config = self.scene([(ORIGIN, ORIGIN, jpeg_bytes())])
        before = set(self.root.iterdir())
        output = self.root / "empty.mp4"
        with self.assertRaises(ValueError):
            write_annotated_video(
                "scene",
                config,
                [],
                MODEL_LABELS,
                output,
                camera_topic=TOPIC,
                start_ns=ORIGIN + 10_000_000_000,
            )
        self.assertEqual(set(self.root.iterdir()), before)

    def test_corrupt_later_frame_cleans_partial_encode(self):
        """A decoding failure after one frame cannot publish a partial final clip."""
        _, config = self.scene(
            [
                (ORIGIN, ORIGIN, jpeg_bytes()),
                (ORIGIN + 100_000_000, ORIGIN + 100_000_000, b"corrupt image payload"),
            ]
        )
        before = set(self.root.iterdir())
        output = self.root / "partial.mp4"
        with self.assertRaises(Exception):
            write_annotated_video(
                "scene", config, [], MODEL_LABELS, output, camera_topic=TOPIC
            )
        self.assertEqual(set(self.root.iterdir()), before)

    def test_unknown_camera_topic_is_an_explicit_error(self):
        """An unavailable topic cannot silently produce a misleading empty video."""
        _, config = self.scene([(ORIGIN, ORIGIN, jpeg_bytes())])
        output = self.root / "wrong_topic.mp4"
        with self.assertRaises(ValueError):
            write_annotated_video(
                "scene",
                config,
                [],
                MODEL_LABELS,
                output,
                camera_topic="/does/not/exist",
            )
        self.assertFalse(output.exists())

    def test_duplicate_receipt_times_keep_both_camera_frames(self):
        """A one-microsecond presentation adjustment must preserve all envelopes."""
        offsets = [0, 100_000_000, 100_000_000, 400_000_000]
        _, config = self.scene(
            [(ORIGIN + offset, ORIGIN + offset, jpeg_bytes()) for offset in offsets]
        )
        output = self.root / "same_time.mp4"
        report = write_annotated_video(
            "scene", config, [], MODEL_LABELS, output, camera_topic=TOPIC
        )
        with av.open(str(output)) as container:
            frames = list(container.decode(video=0))
        self.assertEqual(len(frames), 4)
        times = [float(frame.pts * frame.time_base) for frame in frames]
        self.assertEqual(report["pts_adjustments"], 1)
        self.assertGreater(times[2], times[1])
        np.testing.assert_allclose(
            times, [0, 0.1, 0.100001, 0.4], atol=0.000001, rtol=0
        )


class AnnotationBindingTests(unittest.TestCase):
    """Test sample-time scheduling and display parsing separately from the writer."""

    def fixtures(self):
        """Return two synthetic current labels and four independently named replies."""
        samples = pd.DataFrame(
            [
                dict(
                    sample_key="export/scene/sample_a",
                    sample_id="sample_a",
                    series_key="export/scene",
                    decision_time_ns=ORIGIN,
                    ground_truth_status="complete",
                    action="WAIT",
                ),
                dict(
                    sample_key="export/scene/sample_b",
                    sample_id="sample_b",
                    series_key="export/scene",
                    decision_time_ns=ORIGIN + 2_000_000_000,
                    ground_truth_status="complete",
                    action="STOP",
                ),
            ]
        )
        requests = pd.DataFrame(
            [
                dict(
                    sample_key=sample.sample_key,
                    sample_id=sample.sample_id,
                    series_key=sample.series_key,
                    decision_time_ns=sample.decision_time_ns,
                    repeat_index=1,
                    model=model,
                    output_status="valid",
                    prediction=sample.action,
                    raw_text='{"action":"' + sample.action + '"}',
                    elapsed_s=999.0,
                )
                for sample in samples.itertuples()
                for model in MODEL_LABELS
            ]
        )
        return samples, requests

    def test_events_follow_sample_times_not_saved_inference_duration(self):
        """A999-second saved call must not delay the chosen comparison view."""
        samples, requests = self.fixtures()
        events = build_annotation_events(samples, requests, ACTION_SCHEMA, MODEL_LABELS)
        self.assertEqual(len(events), 6)
        self.assertEqual(
            {event.timestamp_ns for event in events}, {ORIGIN, ORIGIN + 2_000_000_000}
        )
        self.assertEqual(
            {event.sample_id for event in events}, {"sample_a", "sample_b"}
        )
        self.assertEqual(
            {event.track for event in events}, {"ground_truth", "gemma", "qwen"}
        )

    def test_missing_result_creates_no_replacement_but_new_ground_truth_recolors(self):
        """Missing reply differs from an available malformed new reply."""
        samples, requests = self.fixtures()
        requests.loc[
            requests["sample_id"].eq("sample_b") & requests["model"].eq("qwen"),
            "output_status",
        ] = "missing"
        events = build_annotation_events(samples, requests, ACTION_SCHEMA, MODEL_LABELS)
        self.assertEqual(len([event for event in events if event.track == "qwen"]), 1)
        timeline = OverlayTimeline(events, MODEL_LABELS, ORIGIN)
        line = model_line(timeline.lines_at(ORIGIN + 2_000_000_000), "qwen")
        self.assertIn("WAIT", line.text)
        self.assertEqual(line.color, RED)

    def test_malformed_present_response_creates_explicit_clear_event(self):
        """A broken output can never be promoted to its stale parsed_action field."""
        samples, requests = self.fixtures()
        index = requests.index[
            requests["sample_id"].eq("sample_b") & requests["model"].eq("qwen")
        ][0]
        requests.loc[index, ["output_status", "raw_text"]] = ["invalid", "not json"]
        events = build_annotation_events(samples, requests, ACTION_SCHEMA, MODEL_LABELS)
        event = next(
            event
            for event in events
            if event.track == "qwen" and event.sample_id == "sample_b"
        )
        self.assertIsNone(event.action)
        self.assertEqual(event.status, "invalid")

    def test_code_fence_is_optional_display_only_and_preserves_raw_reply(self):
        """Only a complete wrapper may be removed under the explicit display option."""
        row = dict(
            output_status="invalid",
            prediction=None,
            raw_text='```json\n{"action":"WAIT"}\n```',
        )
        before = dict(row)
        self.assertEqual(
            display_prediction(row, ACTION_SCHEMA, True), ("WAIT", "format_wrapped")
        )
        self.assertEqual(
            display_prediction(row, ACTION_SCHEMA, False), (None, "invalid")
        )
        self.assertEqual(row, before)
        for status, raw in [
            ("error", row["raw_text"]),
            ("invalid", "prefix\n" + row["raw_text"]),
            ("invalid", '```json\n{"action":"UNKNOWN"}\n```'),
            ("invalid", "WAIT"),
        ]:
            with self.subTest(status=status, raw=raw):
                action, _ = display_prediction(
                    dict(output_status=status, prediction=None, raw_text=raw),
                    ACTION_SCHEMA,
                    True,
                )
                self.assertIsNone(action)

    def test_draft_reference_emits_unknown_instead_of_raw_action(self):
        """A draft containing WAIT is not a valid current ground-truth target."""
        samples, requests = self.fixtures()
        samples.loc[0, "ground_truth_status"] = "draft"
        events = build_annotation_events(samples, requests, ACTION_SCHEMA, MODEL_LABELS)
        first = next(
            event
            for event in events
            if event.track == "ground_truth" and event.sample_id == "sample_a"
        )
        self.assertIsNone(first.action)
        self.assertEqual(first.status, "unknown")

    def test_ambiguous_repeats_duplicates_or_foreign_time_are_rejected(self):
        """No sorting rule may hide an ambiguous cohort or one-nanosecond mismatch."""
        samples, requests = self.fixtures()
        wrong_repeat = requests.copy()
        wrong_repeat.loc[0, "repeat_index"] = 2
        wrong_time = requests.copy()
        wrong_time.loc[0, "decision_time_ns"] += 1
        wrong_sample = requests.copy()
        wrong_sample.loc[0, "sample_key"] = "elsewhere/sample"
        duplicate = pd.concat([requests, requests.iloc[:1]], ignore_index=True)
        for frame in (wrong_repeat, wrong_time, wrong_sample, duplicate):
            with self.subTest(frame=frame.iloc[0].to_dict()):
                with self.assertRaises(ValueError):
                    build_annotation_events(samples, frame, ACTION_SCHEMA, MODEL_LABELS)

    def test_recording_pathset_and_known_size_bind_alias_to_saved_annotation(self):
        """A different alias recording or modified bag cannot inherit saved actions."""
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            bag = directory / "source.mcap"
            bag.write_bytes(b"source")
            annotations = VideoAnnotations(
                "scene",
                "export/scene",
                (),
                dict(MODEL_LABELS),
                ORIGIN,
                TOPIC,
                (bag.resolve(),),
                {str(bag.resolve()): 6},
                pd.DataFrame(),
                (),
            )
            validate_recording_source(SceneSource("scene", (bag,)), annotations)
            other = directory / "other.mcap"
            other.write_bytes(b"source")
            with self.assertRaises(ValueError):
                validate_recording_source(SceneSource("scene", (other,)), annotations)
            bag.write_bytes(b"changed size")
            with self.assertRaises(ValueError):
                validate_recording_source(SceneSource("scene", (bag,)), annotations)


if __name__ == "__main__":
    unittest.main()
