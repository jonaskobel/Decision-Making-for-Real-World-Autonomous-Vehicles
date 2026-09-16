from contextlib import ExitStack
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
from data_pipeline.feature_extraction._camera import CameraFeatureExtractor
from data_pipeline.feature_extraction.edgar_frontcenter_image_resized_compressed import (
    EdgarFrontcenterImageResizedCompressed as Camera,
)


def pixels(color=(255, 0, 0), fmt="JPEG", size=(64, 48)):
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    return buf.getvalue()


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


class CameraMP4Tests(TestCase):
    def test_last_n_needs_no_video_import_probe_or_output_file(self):
        payload = pixels((20, 30, 40), "PNG")
        original_import = builtins.__import__

        def forbid_video_import(name, *args, **kwargs):
            if name == "av" or name.startswith("av."):
                raise AssertionError("Image-only extraction imported PyAV")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=forbid_video_import), patch.object(
            Camera, "_select_video_encoder", side_effect=AssertionError("Encoder probe")
        ), patch("data_pipeline.feature_extraction._camera.mkdtemp", side_effect=AssertionError("File output")):
            processor = Camera(last_n_picture=5)
            for _ in range(20):
                processor.process(message(payload))
            self.assertEqual(len(processor._tail), 5)
            result = processor.finalize()
            self.assertEqual(len(result.pictures), 5)
            self.assertIsNone(result.video)
            self.assertIsNone(result.video_encoder)

    def test_removed_directory_and_name_parameters_are_not_accepted(self):
        with self.assertRaises(TypeError):
            Camera(last_n_picture=5, dump_path="unused")
        with self.assertRaises(TypeError):
            Camera(last_n_picture=5, name="unused")

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_debug_video_needs_no_path_argument(self):
        with TemporaryDirectory() as directory, patch(
            "data_pipeline.feature_extraction._camera.mkdtemp", return_value=directory
        ):
            with Camera(last_n_picture=5, video=True) as obj:
                obj.process(message(pixels()))
                result = obj.finalize()
            self.assertEqual(result.video.name, "frontcenter.mp4")
            self.assertEqual(result.video.parent.resolve(), Path(directory).resolve())
            self.assertEqual(len(inspect_video(result.video)[3]), 1)
            self.assertIn(result.video_encoder, Camera._VIDEO_ENCODERS)

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_missing_encoder_falls_back_to_native_mpeg4(self):
        with TemporaryDirectory() as directory, patch.object(
            Camera, "_VIDEO_ENCODERS", ("missing_test_encoder", "mpeg4")
        ):
            with Camera(video=True, video_path=Path(directory) / "fallback.mp4") as obj:
                for delta in (0, 70_123_000, 250_321_000):
                    obj.process(message(pixels(), 1_000_000_000 + delta))
                result = obj.finalize()
            self.assertEqual(result.video_encoder, "mpeg4")
            codec, _, _, frames = inspect_video(result.video)
            self.assertEqual(codec, "mpeg4")
            self.assertEqual(len(frames), 3)
            np.testing.assert_allclose([float(f.pts * f.time_base) for f in frames],
                                       [0, .070123, .250321], rtol=0, atol=1 / 60_000)

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_registered_but_unusable_encoder_is_skipped(self):
        original_create = av.CodecContext.create
        attempts = []

        def fail_open():
            raise RuntimeError("Encoder is registered but cannot open")

        def create(name, mode):
            attempts.append(name)
            return NS(open=fail_open) if name == "broken_encoder" else original_create(name, mode)

        with Camera(video=True) as processor, patch.object(
            Camera, "_VIDEO_ENCODERS", ("broken_encoder", "mpeg4")
        ):
            processor._av = NS(CodecContext=NS(create=create))
            frame = av.VideoFrame.from_ndarray(np.zeros((48, 64, 3), dtype=np.uint8), format="rgb24")
            frame = frame.reformat(format="yuv420p")
            processor._select_video_encoder(frame)
            self.assertEqual(processor._video_encoder, "mpeg4")
            self.assertEqual(attempts, ["broken_encoder", "mpeg4"])

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_no_usable_encoder_fails_before_file_creation(self):
        with TemporaryDirectory() as directory, patch.object(
            Camera, "_VIDEO_ENCODERS", ("missing_test_encoder",)
        ):
            path = Path(directory) / "no_video.mp4"
            with Camera(video=True, video_path=path) as obj:
                with self.assertRaisesRegex(RuntimeError, "No usable MP4 encoder"):
                    obj.process(message(pixels()))
            self.assertFalse(path.exists())
            images = Camera(last_n_picture=1)
            images.process(message(pixels()))
            self.assertEqual(len(images.finalize().pictures), 1)

    def test_default_metadata_unchanged_and_getter_does_not_close(self):
        with patch.object(Camera, "_decode_rgb", side_effect=AssertionError("decode")):
            obj = Camera()
            obj.process(message(b"bad image"))
            self.assertEqual(obj.get_values(), {"format": ["jpeg"], "payload_byte_count": [9]})
            obj.process(message(b"bad image", 2_000_000_000))
            result = obj.finalize()
        self.assertEqual(result.sample_count, 2)
        self.assertEqual(result.pictures, ())
        self.assertIsNone(result.video)
        self.assertEqual(obj.get_values()["payload_byte_count"], [9, 9])

    def test_only_last_n_rgb_decoded_and_getter_finalizes(self):
        obj = Camera(last_n_picture=2)
        with patch.object(Camera, "_decode_rgb", wraps=Camera._decode_rgb) as decode:
            obj.process(message(b"corrupt discarded image"))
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
        self.assertFalse(values["pictures"][-1].flags.writeable)
        with self.assertRaises(RuntimeError):
            obj.process(message(pixels()))

    def test_mutable_payload_is_snapshotted(self):
        data = bytearray(pixels((0, 255, 0), "PNG"))
        obj = Camera(last_n_picture=5)
        obj.process(message(data))
        data[:] = b"x" * len(data)
        pictures = obj.get_values()["pictures"]
        self.assertEqual(len(pictures), 1)
        np.testing.assert_array_equal(pictures[0][0, 0], [0, 255, 0])

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_mp4_irregular_times_flush_last_interval_and_original_rgb(self):
        with TemporaryDirectory() as folder:
            directory = Path(folder).resolve() / "new"
            with Camera(last_n_picture=2, video=True, video_path=directory / "scene1.mp4") as obj:
                for index, delta in enumerate([0, 70_123_000, 250_321_000]):
                    obj.process(message(pixels((index * 100, 20, 30)), 1_000_000_000 + delta))
                values = obj.get_values()
                result = obj.finalize()
            self.assertEqual(result.video, directory / "scene1.mp4")
            self.assertEqual(list(directory.iterdir()), [result.video])
            codec, pix_fmt, duration, frames = inspect_video(result.video)
            self.assertIn(codec, ("h264", "mpeg4"))
            self.assertEqual(pix_fmt, "yuv420p")
            self.assertEqual(len(frames), 3)
            np.testing.assert_allclose([float(f.pts * f.time_base) for f in frames],
                                       [0, .070123, .250321], atol=1 / 60_000)
            self.assertAlmostEqual(duration / 1e6, .430519, delta=2 / 60_000)
            self.assertEqual(values["video"], result.video)
            self.assertEqual(len(result.pictures), 2)
            self.assertEqual(result.video_timestamp_source, "header.stamp")
            self.assertEqual(result.video_start_time_ns, 1_000_000_000)
            np.testing.assert_allclose(frames[-1].to_ndarray(format="rgb24")[10, 10],
                                       [200, 20, 30], atol=8)

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_all_camera_classes_share_modes_and_unique_filenames(self):
        classes = [c for c in EXTRACTORS.values() if issubclass(c, CameraFeatureExtractor)]
        self.assertEqual(len(classes), 8)
        with TemporaryDirectory() as directory, ExitStack() as stack:
            paths = []
            for cls in classes:
                self.assertIsInstance(build_extractors([cls.TOPIC])[cls.TOPIC][1], cls)
                obj = stack.enter_context(cls(last_n_picture=5, video=True, video_path=Path(directory) / f"{cls.VIDEO_NAME}.mp4"))
                obj.process(message(pixels()))
                result = obj.finalize()
                self.assertIsInstance(result, cls.RESULT_TYPE)
                paths.append(result.video)
                self.assertEqual(len(result.pictures), 1)
                self.assertIn(inspect_video(result.video)[0], ("h264", "mpeg4"))
            self.assertEqual(len(set(paths)), 8)
            self.assertTrue(all(p.suffix == ".mp4" for p in paths))

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_explicit_video_path_suffix_and_name(self):
        with TemporaryDirectory() as directory:
            for options, expected in [({"video_path": Path(directory) / "custom.mp4"}, "custom.mp4"),
                                      ({"video_path": Path(directory) / "scene.MP4"}, "scene.MP4")]:
                with Camera(video=True, **options) as obj:
                    obj.process(message(pixels()))
                    self.assertEqual(obj.finalize().video.name, expected)
        with self.assertRaises(ValueError):
            Camera(video=True, video_path="old.mkv")

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_empty_no_file_and_single_frame_duration(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "empty"
            with Camera(last_n_picture=5, video=True, video_path=folder / "frontcenter.mp4") as obj:
                self.assertIsNone(obj.get_values()["video"])
                self.assertFalse(folder.exists())
            with Camera(video=True, video_path=Path(directory) / "frontcenter.mp4") as obj:
                obj.process(message(pixels()))
                result = obj.finalize()
            _, _, duration, frames = inspect_video(result.video)
            self.assertEqual(len(frames), 1)
            self.assertEqual(duration, 50_000)

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_video_only_skips_rgb_array_decoder(self):
        with TemporaryDirectory() as directory, patch.object(Camera, "_decode_rgb", side_effect=AssertionError):
            with Camera(video=True, video_path=Path(directory) / "frontcenter.mp4") as obj:
                obj.process(message(pixels()))
                self.assertEqual(obj.finalize().pictures, ())

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_png_and_odd_dimensions_padding(self):
        with TemporaryDirectory() as directory:
            with Camera(last_n_picture=1, video=True, video_path=Path(directory) / "frontcenter.mp4") as obj:
                obj.process(message(pixels((10, 20, 30), "PNG", (63, 47))))
                result = obj.finalize()
            frame = inspect_video(result.video)[3][0]
            self.assertEqual((frame.width, frame.height), (64, 48))
            self.assertEqual(result.pictures[0].shape, (47, 63, 3))

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_existing_file_is_not_overwritten(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "frontcenter.mp4"
            with path.open("xb") as file:
                file.write(b"original")
            with Camera(video=True, video_path=Path(directory) / "frontcenter.mp4") as obj:
                with self.assertRaises(FileExistsError):
                    obj.process(message(pixels()))
                with self.assertRaises(RuntimeError):
                    obj.get_values()
            self.assertEqual(path.read_bytes(), b"original")

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_bad_timestamps_dimensions_clock_and_cleanup(self):
        for kind in ["same", "submicro", "backwards", "size", "clock", "corrupt"]:
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                obj = Camera(video=True, video_path=Path(directory) / "frontcenter.mp4")
                obj.process(message(pixels()))
                stamp = {"same": 1_000_000_000, "submicro": 1_000_000_100,
                         "backwards": 0}.get(kind, 2_000_000_000)
                data = pixels(size=(128, 48)) if kind == "size" else pixels()
                if kind == "corrupt":
                    data = b"broken"
                with self.assertRaises(Exception):
                    if kind == "clock":
                        obj.process_record(message(data, stamp), 3_000_000_000)
                    else:
                        obj.process(message(data, stamp))
                self.assertIsNone(obj._file)
                self.assertIsNone(obj._container)
                with self.assertRaises(RuntimeError):
                    obj.finalize()

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_record_time_can_handle_duplicate_camera_stamps(self):
        with TemporaryDirectory() as directory:
            with Camera(last_n_picture=2, video=True, video_path=Path(directory) / "frontcenter.mp4") as obj:
                obj.process_record(message(pixels(), 0), 3_000_000_000)
                obj.process_record(message(pixels(), 0), 3_150_000_000)
                result = obj.finalize()
            self.assertEqual(result.picture_timestamps_ns, (0, 0))
            self.assertEqual(result.video_timestamp_source, "log_time")
            self.assertEqual(len(inspect_video(result.video)[3]), 2)

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_context_manager_closes_on_reader_error(self):
        with TemporaryDirectory() as directory:
            processor = Camera(video=True, video_path=Path(directory) / "frontcenter.mp4")
            with self.assertRaisesRegex(RuntimeError, "reader failed"):
                with processor:
                    processor.process(message(pixels()))
                    raise RuntimeError("reader failed")
            self.assertIsNone(processor._file)
            self.assertIsNone(processor._container)
            with self.assertRaises(RuntimeError):
                processor.get_values()

    def test_failed_picture_finalization_is_terminal(self):
        processor = Camera(last_n_picture=1)
        processor.process(message(b"invalid image"))
        with self.assertRaises(Exception):
            processor.get_values()
        with self.assertRaises(RuntimeError):
            processor.finalize()
        with self.assertRaises(RuntimeError):
            processor.process(message(pixels()))

    @skipIf(av is None, "Install the video extra to run MP4 tests.")
    def test_invalid_arguments(self):
        for options in [{"last_n_picture": -1}, {"last_n_picture": True}, {"last_n_picture": 1.2},
                        {"video": 1}, {"video": "yes"}, {"video_path": "a.mp4"}]:
            with self.subTest(options=options), self.assertRaises((ValueError, TypeError)):
                Camera(**options)
        for stamp in [True, 1.5, "123", 2**63, -(2**63)-1]:
            with self.subTest(stamp=stamp), TemporaryDirectory() as directory:
                with Camera(video=True, video_path=Path(directory) / "frontcenter.mp4") as obj:
                    with self.assertRaises((ValueError, TypeError)):
                        obj.process_record(message(pixels()), stamp)


if __name__ == "__main__":
    main(verbosity=2)
