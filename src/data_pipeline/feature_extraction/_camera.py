"""Shared compressed-camera extraction with optional RGB tails and direct MP4."""

from collections import deque
from dataclasses import dataclass, field, replace
from fractions import Fraction
from io import BytesIO
from numbers import Integral
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from ._sensor_features import extract_compressed_image
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class CameraFeatures(TopicFeatures):
    """Metadata and RGB pictures; debug video is only written to disk."""

    pictures: tuple[NDArray[np.uint8], ...] = field(default=(), repr=False)
    picture_timestamps_ns: tuple[int, ...] = ()


class CameraFeatureExtractor(TopicFeatureExtractor):
    """Collect metadata, last N RGB pictures, and/or an optional debug MP4.

    Nothing is pixel-decoded in metadata-only mode. Picture-only mode retains
    N compressed images and decodes them at finalization. Video mode decodes and
    encodes each image directly into MP4, without an intermediate video file.
    The RGB pictures remain independent of the lossy debug-video encoding.
    No video imports, encoder probes, or file writes occur in picture-only mode.

    Video uses supplied MCAP recording times, otherwise message stamps, rounded
    to the encoder time base (1 us for H.264, 1/60000 s for MPEG-4). Timestamps
    must increase at that precision; use the bag
    extractor when camera stamps repeat. No frames are silently dropped.
    The last frame lasts one previous interval, or 50 ms for a single frame.
    Odd dimensions are padded on the right/bottom for yuv420p video only.

    With video=True, video_path is the required OUTPUT DIRECTORY. The filename
    is name + '.mp4', or the camera-specific VIDEO_NAME + '.mp4' by default.
    Debug video and its metadata are not included in the returned features.
    Files are never overwritten. An empty window produces no video file.
    get_values() finalizes media-enabled instances; use a new one per window.
    Use a context manager to release resources if the bag reader itself fails.
    """

    MESSAGE_TYPE = "sensor_msgs/msg/CompressedImage"
    RESULT_TYPE = CameraFeatures
    NUMERIC_FIELDS = frozenset(("payload_byte_count",))
    RECORD_FIELDS = frozenset(("format",))
    VIDEO_NAME = "camera"
    _VIDEO_ENCODERS = ("libx264", "libopenh264", "h264_videotoolbox", "mpeg4")

    def __init__(self, *, last_n_picture=0, video=False, video_path=None, name=None):
        if isinstance(last_n_picture, bool) or not isinstance(last_n_picture, Integral):
            raise TypeError("last_n_picture must be a nonnegative integer.")
        if last_n_picture < 0:
            raise ValueError("last_n_picture must be nonnegative.")
        if not isinstance(video, bool):
            raise TypeError("video must be bool.")
        path = None
        if video:
            if video_path is None:
                raise ValueError(
                    "video=True requires video_path: the output directory."
                )
            filename = self.VIDEO_NAME if name is None else name
            if (
                not isinstance(filename, str)
                or not filename.strip()
                or filename in (".", "..")
                or Path(filename).name != filename
            ):
                raise ValueError("name must be a filename, not a path.")
            if not filename.lower().endswith(".mp4"):
                filename += ".mp4"
            path = Path(video_path).expanduser().resolve() / filename

        super().__init__()
        self._tail = deque(maxlen=int(last_n_picture))
        self._video_enabled = video
        self._video_path = path
        self._av = None
        if video:
            try:
                import av
            except ImportError as exc:
                raise ImportError(
                    'MP4 export requires PyAV: pip install -e ".[video]"'
                ) from exc
            self._av = av
        self._video_encoder = None
        self._video_time_base = Fraction(1, 1_000_000)
        self._container = self._file = self._stream = None
        self._decoder = self._decoder_name = None
        self._pending_packet = None
        self._last_packet_duration = None
        self._frame_size = None
        self._origin_ns = self._last_video_pts = None
        self._video_timestamp_source = None
        self._closed = False

    def _extract_row(self, message):
        return extract_compressed_image(message)

    def process(self, message, *, timestamp_ns=None):
        if self._closed:
            raise RuntimeError("The extractor is closed. Use a new instance.")
        try:
            super().process(message, timestamp_ns=timestamp_ns)
            if not self._tail.maxlen and not self._video_enabled:
                return
            payload = bytes(message.data)
            stamp = self._timestamps_ns[-1]
            if self._video_enabled:
                video_stamp = stamp if timestamp_ns is None else timestamp_ns
                source = (
                    self._timestamp_sources[-1] if timestamp_ns is None else "log_time"
                )
                if isinstance(video_stamp, bool) or not isinstance(
                    video_stamp, Integral
                ):
                    raise TypeError(
                        "Video timestamp must be an integer in nanoseconds."
                    )
                if not -(2**63) <= video_stamp < 2**63:
                    raise ValueError("Video timestamp is outside the int64 range.")
                if self._video_timestamp_source not in (None, source):
                    raise ValueError(
                        "Video timestamp source changed within the stream."
                    )
                self._write_video(payload, int(video_stamp))
                self._video_timestamp_source = source
            if self._tail.maxlen:
                self._tail.append((stamp, payload))
        except Exception:
            self.close()
            raise

    @staticmethod
    def _decode_rgb(payload):
        from PIL import Image

        with Image.open(BytesIO(payload)) as image:
            rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        rgb.setflags(write=False)
        return rgb

    def _decode_video_frame(self, payload):
        from PIL import Image

        with Image.open(BytesIO(payload)) as image:
            codec = {"JPEG": "mjpeg", "PNG": "png"}.get(image.format)
        if codec is None:
            raise ValueError("MP4 export supports JPEG and PNG compressed images.")
        if codec != self._decoder_name:
            self._decoder = self._av.CodecContext.create(codec, "r")
            self._decoder.thread_count = 1
            self._decoder_name = codec
        frames = self._decoder.decode(self._av.Packet(payload))
        if len(frames) != 1:
            raise ValueError("Each compressed image must decode to exactly one frame.")
        return frames[0]

    def _write_video(self, payload, timestamp_ns):
        origin = timestamp_ns if self._origin_ns is None else self._origin_ns
        frame = self._decode_video_frame(payload)
        size = (frame.width, frame.height)
        if self._frame_size is not None and size != self._frame_size:
            raise ValueError("Image dimensions changed during video export.")
        if frame.width % 2 or frame.height % 2:
            rgb = frame.to_ndarray(format="rgb24")
            rgb = np.pad(rgb, ((0, frame.height % 2), (0, frame.width % 2), (0, 0)))
            frame = self._av.VideoFrame.from_ndarray(rgb, format="rgb24")

        # Convert JPEG full-range samples and metadata to video limited range.
        frame = frame.reformat(
            format="yuv420p",
            src_color_range=frame.color_range,
            dst_color_range=1,
        )
        frame.color_range = 1

        if self._container is None:
            self._select_video_encoder(frame)
            path = self._video_path
            path.parent.mkdir(parents=True, exist_ok=True)
            self._file = path.open("xb")
            self._container = self._av.open(self._file, mode="w", format="mp4")
            self._stream = self._container.add_stream(self._video_encoder, rate=20)
            self._configure_encoder(
                self._stream.codec_context, self._video_encoder, frame
            )
            self._stream.time_base = self._video_time_base
            self._frame_size = size
            self._origin_ns = origin

        ticks = Fraction(timestamp_ns - origin, 1_000_000_000) / self._video_time_base
        pts = round(ticks)
        if self._last_video_pts is not None and pts <= self._last_video_pts:
            raise ValueError(
                "Video timestamps must increase at the encoder's time precision. "
                "Use ros_bag_extract/process_record for repeated camera stamps."
            )
        frame.pts = pts
        frame.time_base = self._video_time_base
        self._mux_packets(self._stream.encode(frame))
        self._last_video_pts = pts

    @staticmethod
    def _encoder_time_base(name):
        # MPEG-4 Part 2 rejects time-base denominators above 65535.
        return Fraction(1, 60_000 if name == "mpeg4" else 1_000_000)

    def _configure_encoder(self, context, name, frame):
        context.width, context.height = frame.width, frame.height
        context.pix_fmt = "yuv420p"
        context.time_base = self._encoder_time_base(name)
        context.framerate = Fraction(20, 1)
        context.max_b_frames = 0
        context.thread_count = 2
        context.color_range = 1
        if name == "libx264":
            context.options = {
                "preset": "ultrafast",
                "crf": "20",
                "tune": "zerolatency",
            }
        else:
            context.bit_rate = max(2_000_000, frame.width * frame.height * 8)
            if name == "h264_videotoolbox":
                context.options = {"realtime": "1"}

    def _select_video_encoder(self, frame):
        """Probe actual encoding, not only registration (hardware can fail)."""
        errors = []
        for name in self._VIDEO_ENCODERS:
            context = None
            try:
                context = self._av.CodecContext.create(name, "w")
                self._configure_encoder(context, name, frame)
                context.open()
                frame.pts = 0
                frame.time_base = context.time_base
                packets = context.encode(frame) + context.encode(None)
                if len(packets) != 1 or packets[0].pts != 0:
                    raise ValueError("Encoder did not return one timestamped frame.")
            except Exception as exc:
                errors.append(f"{name}: {exc}")
            else:
                self._video_encoder = name
                self._video_time_base = self._encoder_time_base(name)
                return
            finally:
                # Drop the temporary context, including any hardware session.
                context = None
        raise RuntimeError(
            "No usable MP4 encoder is available. RGB picture extraction still "
            "works with video=False. Tried: " + "; ".join(errors)
        )

    def _mux_packets(self, packets):
        # No B-frames: packet order equals display order. Retain one packet to
        # derive its duration from the next PTS instead of assuming fixed FPS.
        for packet in packets:
            if self._pending_packet is not None:
                previous = self._pending_packet
                duration = (
                    packet.pts * packet.time_base - previous.pts * previous.time_base
                )
                previous.duration = int(duration / previous.time_base)
                if previous.duration <= 0:
                    raise ValueError(
                        "Encoder produced non-increasing video timestamps."
                    )
                self._last_packet_duration = previous.duration * previous.time_base
                self._container.mux(previous)
            self._pending_packet = packet

    def _close_video(self):
        container, file = self._container, self._file
        self._container = self._file = self._stream = None
        self._decoder = self._decoder_name = None
        self._pending_packet = None
        try:
            if container is not None:
                container.close()
        finally:
            if file is not None:
                file.close()

    def finalize(self):
        if self._result is not None:
            return self._result
        if self._closed:
            raise RuntimeError("Extraction was closed before successful finalization.")
        try:
            pictures = tuple(self._decode_rgb(data) for _, data in self._tail)
            picture_stamps = tuple(stamp for stamp, _ in self._tail)
            if self._stream is not None:
                self._mux_packets(self._stream.encode())
            if self._pending_packet is not None:
                duration = self._last_packet_duration or Fraction(1, 20)
                self._pending_packet.duration = max(
                    1, int(duration / self._pending_packet.time_base)
                )
                self._container.mux(self._pending_packet)
            self._close_video()
            result = super().finalize()
            self._result = replace(
                result,
                pictures=pictures,
                picture_timestamps_ns=picture_stamps,
            )
            self._tail.clear()
            self._closed = True
            return self._result
        except Exception:
            self.close()
            raise

    def get_values(self):
        """Return metadata lists and requested RGB pictures, never debug video.

        With pictures/video enabled this finalizes the window, including the
        MP4 trailer. Repeated calls reuse the result. Metadata-only calls before
        finalize() retain the original non-closing FeatureExtractor behavior.
        """
        if self._closed and self._result is None:
            raise RuntimeError("Extraction was closed before successful finalization.")
        if not self._tail.maxlen and not self._video_enabled and self._result is None:
            return super().get_values()
        result = self.finalize()
        values = {
            "format": list(result.format),
            "payload_byte_count": [
                int(value) for value in result.payload_byte_count.values()
            ],
        }
        if self._tail.maxlen:
            values["pictures"] = result.pictures
            values["picture_timestamps_ns"] = result.picture_timestamps_ns
        return values

    def close(self):
        """Abort unfinished extraction; a partial video may remain on disk."""
        self._closed = True
        self._tail.clear()
        self._close_video()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
