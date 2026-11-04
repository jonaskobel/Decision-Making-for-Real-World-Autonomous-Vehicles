"""Bounded compressed image cache. Pixels are decoded only for confirmed samples."""

from collections import deque
from dataclasses import dataclass
from io import BytesIO

from PIL import Image

from ..types import BagMessage, ChannelUpdate
from ..extraction.helpers import stamp, update, array


@dataclass(frozen=True)
class CameraFrame:
    """Compressed frame.

    Args: source_ns/received_ns are timestamps; frame_id is the optical frame;
        payload is original compressed data; format is the ROS format string.
    """

    source_ns: int
    received_ns: int
    frame_id: str
    payload: bytes
    format: str


class CameraBuffer:
    """Selected camera cache.

    Args: topic selects CompressedImage; max_age_s bounds image choice and retention.
    """

    def __init__(self, topic: str, max_age_s: float):
        """Initialize cache. Args: topic and age in seconds. Returns: None."""
        self.topic = topic
        self.max_age_ns = int(max_age_s * 1e9)
        self.frames = deque()

    def add(self, message: BagMessage) -> None:
        """Cache original bytes.

        Args: message must be a sensor_msgs/CompressedImage envelope.
        Returns: None; expired frames are released.
        """

        data = message.data
        self.frames.append(
            CameraFrame(
                stamp(data.header.stamp),
                message.received_ns,
                data.header.frame_id,
                bytes(data.data),
                data.format,
            )
        )
        cutoff = message.received_ns - self.max_age_ns
        while self.frames and self.frames[0].received_ns < cutoff:
            self.frames.popleft()

    def select(self, timestamp_ns: int) -> CameraFrame | None:
        """Select the latest admissible measurement.

        Args: timestamp_ns is the decision cutoff.
        Returns: Frame with greatest source timestamp, or None.
        """

        eligible = [
            frame
            for frame in self.frames
            if 0 <= timestamp_ns - frame.received_ns <= self.max_age_ns
            and 0 <= timestamp_ns - frame.source_ns <= self.max_age_ns
        ]
        return max(eligible, key=lambda f: (f.source_ns, f.received_ns), default=None)

    def decode(self, frame: CameraFrame) -> bytes:
        """Decode and normalize to RGB JPEG.

        Args: frame is selected original compressed data.
        Returns: JPEG bytes. Raises: Pillow errors for corrupt/unsupported data.
        """

        with Image.open(BytesIO(frame.payload)) as image:
            target = BytesIO()
            image.convert("RGB").save(target, format="JPEG", quality=95)
        return target.getvalue()


class CameraInfoExtractor:
    """Calibration producer.

    Args: topic is the selected CameraInfo topic. Calibration is persistent context.
    """

    provides = ("camera.calibration",)

    def __init__(self, topic: str):
        """Store topic. Args: topic is an exact ROS name. Returns: None."""

        self.topics = (topic,)

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Preserve calibration.

        Args: message contains sensor_msgs/CameraInfo.
        Returns: Persistent calibration; image resizing is not silently assumed.
        """

        m = message.data
        data = {
            "width": int(m.width),
            "height": int(m.height),
            "k": array(m.k),
            "r": array(m.r),
            "p": array(m.p),
            "d": array(m.d),
            "distortion_model": m.distortion_model,
            "binning_x": int(m.binning_x),
            "binning_y": int(m.binning_y),
            "roi": {
                "x_offset": int(m.roi.x_offset),
                "y_offset": int(m.roi.y_offset),
                "width": int(m.roi.width),
                "height": int(m.roi.height),
                "do_rectify": bool(m.roi.do_rectify),
            },
        }
        return (update("camera.calibration", message, data, True),)
