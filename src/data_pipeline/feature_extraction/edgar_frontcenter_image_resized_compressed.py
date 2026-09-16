"""Camera metadata, optional last N RGB images, and timestamped JPEG video."""

from collections import deque
from dataclasses import dataclass, field, replace
from fractions import Fraction
from io import BytesIO
from numbers import Integral
from pathlib import Path
from tempfile import mkdtemp

import numpy as np
from numpy.typing import NDArray

from ._sensor_features import extract_compressed_image
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarFrontcenterImageResizedCompressedFeatures(TopicFeatures):
    """Metadata for all samples; pictures contains only the selected tail."""

    pictures: tuple[NDArray[np.uint8], ...] = field(default=(), repr=False)
    picture_timestamps_ns: tuple[int, ...] = ()
    video: Path | None = None
    video_timestamp_source: str | None = None
    video_start_time_ns: int | None = None


class EdgarFrontcenterImageResizedCompressed(TopicFeatureExtractor):
    """Keep metadata by default, decode only the last N requested pictures.

    Video is a Matroska (.mkv) file containing the original JPEG packets.
    Video uses supplied recording times, otherwise message stamps, at the
    container's millisecond precision. The last frame uses the preceding
    interval (zero for one frame). Picture timestamps remain message stamps.
    Video requires JPEG, fixed dimensions and strictly increasing timestamps.
    Pictures also support PNG and are returned oldest-to-newest as uint8 RGB.
    Set dump_path and name="scene1" to write dump_path/scene1.mkv.
    With dump_path alone the filename is frontcenter.mkv. Alternatively,
    video_path specifies the complete filename; do not combine both forms.
    Use a context manager to close the file if the bag reader itself fails.
    """

    TOPIC = "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed"
    MESSAGE_TYPE = "sensor_msgs/msg/CompressedImage"
    RESULT_TYPE = EdgarFrontcenterImageResizedCompressedFeatures
    NUMERIC_FIELDS = frozenset(("payload_byte_count",))
    RECORD_FIELDS = frozenset(("format",))

    def __init__(
        self,
        *,
        last_n_picture=0,
        video=False,
        dump_path=None,
        name=None,
    ):

        if dump_path is not None:
            filename = "frontcenter" if name is None else name

            if not isinstance(filename, str):
                raise TypeError("name must be a string.")

            if not filename.lower().endswith(".mp4"):
                filename += ".mp4"

            video_path = Path(dump_path).expanduser() / filename
        path = (
            Path(video_path).expanduser().resolve() if video_path is not None else None
        )

        if path is not None and path.suffix.lower() != ".mp4":
            raise ValueError("The JPEG video output must use a .mkv extension.")

        super().__init__()
        self._tail = deque(maxlen=int(last_n_picture))
        self._video_enabled = video
        self._requested_path = path
        self._video_path = None
        self._av = None
        if video:
            import av  # Optional dependency; unused in metadata/pictures mode.

            self._av = av
        self._container = self._file = self._stream = None
        self._pending_packet = None
        self._frame_size = None
        self._origin_ns = self._last_video_ns = None
        self._last_interval_ns = 0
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

            # bytes(bytes_value) is zero-copy; mutable ROS buffers are copied.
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

    def _write_video(self, payload, timestamp_ns):
        from PIL import Image

        # Inspect only the header; do not decode pixels for video export.
        with Image.open(BytesIO(payload)) as image:
            if image.format != "JPEG":
                raise ValueError("Fast video export requires JPEG-compressed images.")

            size = image.size
        if self._frame_size is not None and size != self._frame_size:
            raise ValueError("Image dimensions changed during video export.")

        if self._last_video_ns is not None and timestamp_ns <= self._last_video_ns:
            raise ValueError("Video timestamps must be strictly increasing.")

        if self._container is None:
            path = self._requested_path
            if path is None:
                path = Path(mkdtemp(prefix="edgar-video-")) / "frontcenter.mp4"
            path.parent.mkdir(parents=True, exist_ok=True)
            self._file = path.open("xb")  # Never overwrite an existing video.
            self._video_path = path
            self._container = self._av.open(self._file, mode="w", format="mp4")
            with self._av.open(BytesIO(payload), format="mjpeg") as source:
                self._stream = self._container.add_stream_from_template(
                    source.streams.video[0]
                )

            self._stream.time_base = Fraction(1, 1_000)
            self._frame_size = size
            self._origin_ns = timestamp_ns

        # Hold one packet so its duration can be set from the next timestamp.
        if self._pending_packet is not None:
            self._last_interval_ns = timestamp_ns - self._last_video_ns
            # Ganzzahlige Division durch 1.000.000, um ms zu erhalten
            self._pending_packet.duration = self._last_interval_ns // 1_000_000
            self._container.mux(self._pending_packet)

        packet = self._av.Packet(payload)
        packet.stream = self._stream

        # Korrektur der PTS/DTS (Differenz berechnen und in Millisekunden umrechnen)
        diff_ms = (timestamp_ns - self._origin_ns) // 1_000_000
        packet.pts = packet.dts = diff_ms
        packet.is_keyframe = True
        self._pending_packet = packet
        self._last_video_ns = timestamp_ns

    def _close_video(self):
        container, file = self._container, self._file
        self._container = self._file = self._stream = None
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
            if self._pending_packet is not None:
                self._pending_packet.duration = self._last_interval_ns
                self._container.mux(self._pending_packet)
            self._close_video()
            result = super().finalize()
            self._result = replace(
                result,
                pictures=pictures,
                picture_timestamps_ns=picture_stamps,
                video=self._video_path,
                video_timestamp_source=self._video_timestamp_source,
                video_start_time_ns=self._origin_ns,
            )
            self._tail.clear()
            self._closed = True
            return self._result
        except Exception:
            self.close()
            raise

    def close(self):
        """Abort unfinished extraction; a partial video may remain on disk."""
        self._closed = True
        self._tail.clear()
        self._close_video()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
