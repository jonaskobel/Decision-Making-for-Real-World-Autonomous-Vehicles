from contextlib import ExitStack
from dataclasses import fields
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase, main, skipIf
from unittest.mock import patch
import builtins

try:
    import av
except ImportError:
    av = None
import numpy as np
from PIL import Image

from data_pipeline.feature_extraction import EXTRACTORS, build_extractors
from data_pipeline.feature_extraction._camera import CameraFeatureExtractor, CameraFeatures
from data_pipeline.feature_extraction.edgar_frontcenter_image_resized_compressed import (
    EdgarFrontcenterImageResizedCompressed as Camera,
)


def pixels(color=(255, 0, 0), fmt="JPEG", size=(64, 48)):
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def message(data, stamp=1_000_000_000):
    sec, nanosec = divmod(stamp, 1_000_000_000)
    return NS(data=data, format="jpeg", header=NS(
        stamp=NS(sec=sec, nanosec=nanosec), frame_id="camera"))


def inspect_video(path):
    with av.open(str(path)) as container:
        codec = container.streams.video[0].codec_context.name
        pix_fmt = container.streams.video[0].codec_context.pix_fmt
        duration = container.duration
        frames = list(container.decode(video=0))
    return codec, pix_fmt, duration, frames


class CameraPictureTests(TestCase):
    def assert_no_video_output(self, processor):
        result = processor.finalize()
        self.assertFalse(any(field.name.startswith("video") for field in fields(result)))
        self.assertFalse(any(key.startswith("video") for key in processor.get_values()))
        self.assertFalse(hasattr(result, "video"))
        return result

    def test_default_metadata_stays_unchanged(self):
        with patch.object(Camera, "_decode_rgb", side_effect=AssertionError("decode")):
            obj = Camera()
            obj.process(message(b"bad image"))
            self.assertEqual(obj.get_values(), {"format": ["jpeg"], "payload_byte_count": [9]})
            obj.process(message(b"bad image", 2_000_000_000))
            result = self.assert_no_video_output(obj)
        self.assertEqual(result.sample_count, 2)
        self.assertEqual(result.pictures, ())

    def test_only_last_n_rgb_images_are_decoded(self):
        obj = Camera(last_n_picture=2)
        with patch.object(Camera, "_decode_rgb", wraps=Camera._decode_rgb) as decode:
            obj.process(message(b"discarded corrupt image"))
            obj.process(message(pixels((255, 0, 0), "PNG"), 2_000_000_000))
            obj.process(message(pixels((0, 0, 255), "PNG"), 3_000_000_000))
            self.assertEqual(decode.call_count, 0)
            values = obj.get_values()
            self.assertEqual(decode.call_count, 2)
            self.assertIs(values["pictures"], obj.finalize().pictures)
            obj.get_values()
            self.assertEqual(decode.call_count, 2)
        self.assertEqual(values["picture_timestamps_ns"], (2_000_000_000, 3_000_000_000))
        np.testing.assert_array_equal(values["pictures"][-1][0, 0], [0, 0, 255])
        self.assertEqual(values["pictures"][-1].dtype, np.uint8)
        self.assertFalse(values["pictures"][-1].flags.writeable)
        self.assert_no_video_output(obj)
        with self.assertRaises(RuntimeError):
            obj.process(message(pixels()))

    def test_picture_mode_ignores_output_settings_and_needs_no_pyav(self):
        payload = pixels((20, 30, 40), "PNG")
        original_import = builtins.__import__

        def forbid_video_import(name, *args, **kwargs):
            if name == "av" or name.startswith("av."):
                raise AssertionError("Image-only extraction imported PyAV")
            return original_import(name, *args, **kwargs)

        with TemporaryDirectory() as directory, patch("builtins.__import__", side_effect=forbid_video_import), patch.object(
            Camera, "_select_video_encoder", side_effect=AssertionError("Encoder probe")
        ), patch.object(Path, "mkdir", side_effect=AssertionError("Directory creation")), patch.object(
            Path, "open", side_effect=AssertionError("File output")
        ):
            obj = Camera(last_n_picture=5, video=False, video_path=directory, name="ignored")
            for _ in range(20):
                obj.process(message(payload))
            self.assertEqual(len(obj._tail), 5)
            self.assertEqual(len(self.assert_no_video_output(obj).pictures), 5)

    def test_mutable_payload_is_snapshotted_and_short_tail_is_allowed(self):
        data = bytearray(pixels((0, 255, 0), "PNG"))
        obj = Camera(last_n_picture=5)
        obj.process(message(data))
        data[:] = b"x" * len(data)
        pictures = obj.get_values()["pictures"]
        self.assertEqual(len(pictures), 1)
        np.testing.assert_array_equal(pictures[0][0, 0], [0, 255, 0])

    def test_missing_output_directory_fails_before_video_import(self):
        with self.assertRaisesRegex(ValueError, "output directory"):
            Camera(video=True)
        with self.assertRaises(TypeError):
            Camera(dump_path="unused")

    def test_invalid_basic_options(self):
        for options in [{"last_n_picture": -1}, {"last_n_picture": True},
                        {"last_n_picture": 1.2}, {"video": 1}, {"video": "yes"}]:
            with self.subTest(options=options), self.assertRaises((ValueError, TypeError)):
                Camera(**options)
        for name in ("", "..", "../scene", "/scene", 3):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Camera(video=True, video_path="unused", name=name)

    def test_failed_picture_finalization_is_terminal(self):
        obj = Camera(last_n_picture=1)
        obj.process(message(b"invalid image"))
        with self.assertRaises(Exception):
            obj.get_values()
        with self.assertRaises(RuntimeError):
            obj.finalize()

    def test_result_schema_contains_no_video_fields(self):
        self.assertFalse(any(field.name.startswith("video") for field in fields(CameraFeatures)))


@skipIf(av is None, "Install the video extra to run MP4 tests.")
class CameraVideoTests(TestCase):
    def assert_no_video_output(self, processor):
        result = processor.finalize()
        self.assertFalse(any(field.name.startswith("video") for field in fields(result)))
        self.assertFalse(any(key.startswith("video") for key in processor.get_values()))
        return result

    def test_directory_and_optional_name(self):
        with TemporaryDirectory() as directory:
            for name, filename in ((None, "frontcenter.mp4"), ("scene1", "scene1.mp4"),
                                   ("scene2.mp4", "scene2.mp4")):
                with self.subTest(name=name), Camera(video=True, video_path=directory, name=name) as obj:
                    obj.process(message(pixels()))
                    self.assert_no_video_output(obj)
                self.assertEqual(len(inspect_video(Path(directory) / filename)[3]), 1)

    def test_all_eight_cameras_have_distinct_default_names(self):
        classes = [cls for cls in EXTRACTORS.values() if issubclass(cls, CameraFeatureExtractor)]
        self.assertEqual(len(classes), 8)
        with TemporaryDirectory() as directory, ExitStack() as stack:
            for cls in classes:
                self.assertIsInstance(build_extractors([cls.TOPIC])[cls.TOPIC][1], cls)
                obj = stack.enter_context(cls(last_n_picture=5, video=True, video_path=directory))
                obj.process(message(pixels()))
                result = self.assert_no_video_output(obj)
                self.assertIsInstance(result, cls.RESULT_TYPE)
                self.assertEqual(len(result.pictures), 1)
                self.assertEqual(len(inspect_video(Path(directory) / f"{cls.VIDEO_NAME}.mp4")[3]), 1)
            self.assertEqual(len(list(Path(directory).glob("*.mp4"))), 8)

    def test_irregular_timestamps_rgb_and_get_values_finalization(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "new"
            with Camera(last_n_picture=2, video=True, video_path=folder) as obj:
                for index, delta in enumerate((0, 70_123_000, 250_321_000)):
                    obj.process(message(pixels((index * 100, 20, 30)), 1_000_000_000 + delta))
                values = obj.get_values()
                result = self.assert_no_video_output(obj)
            codec, pix_fmt, duration, frames = inspect_video(folder / "frontcenter.mp4")
            self.assertIn(codec, ("h264", "mpeg4"))
            self.assertEqual(pix_fmt, "yuv420p")
            self.assertEqual(len(frames), 3)
            np.testing.assert_allclose([float(frame.pts * frame.time_base) for frame in frames],
                                       [0, .070123, .250321], rtol=0, atol=1 / 60_000)
            self.assertAlmostEqual(duration / 1e6, .430519, delta=2 / 60_000)
            self.assertEqual(len(result.pictures), 2)
            self.assertEqual(set(values), {"format", "payload_byte_count", "pictures", "picture_timestamps_ns"})
            np.testing.assert_allclose(frames[-1].to_ndarray(format="rgb24")[10, 10],
                                       [200, 20, 30], atol=8)

    def test_video_only_returns_metadata_only(self):
        with TemporaryDirectory() as directory, patch.object(Camera, "_decode_rgb", side_effect=AssertionError):
            with Camera(video=True, video_path=directory) as obj:
                obj.process(message(pixels()))
                self.assertEqual(set(obj.get_values()), {"format", "payload_byte_count"})
            self.assertTrue((Path(directory) / "frontcenter.mp4").is_file())

    def test_empty_window_does_not_create_directory(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "not_created"
            with Camera(video=True, video_path=folder) as obj:
                self.assert_no_video_output(obj)
            self.assertFalse(folder.exists())

    def test_existing_files_are_not_overwritten(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "frontcenter.mp4"
            with path.open("xb") as file:
                file.write(b"original")
            with Camera(video=True, video_path=directory) as obj:
                with self.assertRaises(FileExistsError):
                    obj.process(message(pixels()))
            self.assertEqual(path.read_bytes(), b"original")

    def test_codec_fallback_still_works(self):
        with TemporaryDirectory() as directory, patch.object(
            Camera, "_VIDEO_ENCODERS", ("missing_encoder", "mpeg4")
        ):
            with Camera(video=True, video_path=directory) as obj:
                for delta in (0, 70_123_000, 250_321_000):
                    obj.process(message(pixels(), 1_000_000_000 + delta))
                self.assert_no_video_output(obj)
            codec, _, _, frames = inspect_video(Path(directory) / "frontcenter.mp4")
            self.assertEqual(codec, "mpeg4")
            self.assertEqual(len(frames), 3)

    def test_recording_time_handles_duplicate_camera_stamps(self):
        with TemporaryDirectory() as directory:
            with Camera(last_n_picture=2, video=True, video_path=directory) as obj:
                obj.process_record(message(pixels(), 0), 3_000_000_000)
                obj.process_record(message(pixels(), 0), 3_150_000_000)
                result = self.assert_no_video_output(obj)
            self.assertEqual(result.picture_timestamps_ns, (0, 0))
            self.assertEqual(len(inspect_video(Path(directory) / "frontcenter.mp4")[3]), 2)

    def test_reader_error_closes_video_resources(self):
        with TemporaryDirectory() as directory:
            obj = Camera(video=True, video_path=directory)
            with self.assertRaisesRegex(RuntimeError, "reader failed"):
                with obj:
                    obj.process(message(pixels()))
                    raise RuntimeError("reader failed")
            self.assertIsNone(obj._file)
            self.assertIsNone(obj._container)
            with self.assertRaises(RuntimeError):
                obj.get_values()


if __name__ == "__main__":
    main(verbosity=2)
