"""Optional side-camera views using the existing causal image buffers."""

from collections.abc import Collection, Mapping
import re
from types import MappingProxyType

from utils.validation import positive

from ..types import BagMessage
from .camera import CameraBuffer, CameraFrame

SIDE_CAMERA_ROLES = frozenset(("front_left", "front_right", "rear_left", "rear_right"))


def side_image_filename(role: str) -> str:
    """Return a safe side-image basename.

    Args: role is one of the four supported side-camera positions.
    Returns: A JPEG basename. Raises: ValueError for unknown or unsafe roles.
    """
    if role not in SIDE_CAMERA_ROLES:
        raise ValueError(f"Unsupported side-camera role: {role!r}")
    return f"camera_{role}.jpg"


def validated_topics(topics: Mapping[str, str]) -> dict[str, str]:
    """Validate and copy explicit camera wiring.

    Args: topics maps supported side-camera roles to distinct ROS topic names.
    Returns: Independent mapping. Raises: ValueError for invalid wiring.
    """
    result = {}
    for role, topic in topics.items():
        side_image_filename(role)
        if (
            not isinstance(topic, str)
            or re.fullmatch(r"(?:/[A-Za-z_][A-Za-z0-9_]*)+", topic) is None
        ):
            raise ValueError(
                f"Side-camera topic must be an absolute ROS name: {topic!r}"
            )
        if topic in result.values():
            raise ValueError(f"Side-camera topics must be distinct: {topic}")
        result[role] = topic
    return result


def frame_metadata(
    topic: str, frame: CameraFrame | None, timestamp_ns: int, reason: str | None
) -> dict:
    """Describe image availability without embedding pixels.

    Args: topic identifies a view; frame is causally selected; timestamp_ns is the
        decision time; reason explains a missing view.
    Returns: JSON-compatible source, receipt and optical-frame information.
    """
    return {
        "status": "available" if frame is not None else "missing",
        "reason": reason,
        "topic": topic,
        "frame_id": None if frame is None else frame.frame_id,
        "source_time_ns": None if frame is None else str(frame.source_ns),
        "received_time_ns": None if frame is None else str(frame.received_ns),
        "age_s": None if frame is None else (timestamp_ns - frame.source_ns) / 1e9,
        "received_age_s": (
            None if frame is None else (timestamp_ns - frame.received_ns) / 1e9
        ),
    }


class CameraViews:
    """Independent optional side-camera buffers; no sample-eligibility policy.

    Args: topics maps side-camera roles to CompressedImage topics; max_age_s bounds
        both source and receipt age, just as for the existing front camera.
    """

    def __init__(self, topics: Mapping[str, str], max_age_s: float):
        """Create bounded buffers. Raises: ValueError for invalid wiring or age."""
        positive("camera_max_age_s", max_age_s)
        if int(max_age_s * 1e9) < 1:
            raise ValueError("camera_max_age_s must be at least one nanosecond")
        self.topics = MappingProxyType(validated_topics(topics))
        self._buffers = {
            role: CameraBuffer(topic, max_age_s) for role, topic in self.topics.items()
        }
        self._by_topic = {buffer.topic: buffer for buffer in self._buffers.values()}

    def add(self, message: BagMessage) -> None:
        """Cache a configured image without decoding.

        Args: message is a chronological bag envelope. Unrelated topics are ignored.
        Returns: None; each existing CameraBuffer owns its retention policy.
        """
        buffer = self._by_topic.get(message.topic)
        if buffer is not None:
            buffer.add(message)

    def select(
        self, timestamp_ns: int, available_topics: Collection[str] | None = None
    ) -> tuple[dict[str, dict], dict[str, bytes]]:
        """Select each view independently at one decision cutoff.

        Args: timestamp_ns is inclusive; available_topics optionally distinguishes
            an unrecorded topic from one without a fresh admissible image.
        Returns: Metadata and JPEG bytes keyed by role. Missing views have metadata
            but no image bytes; they never invalidate another view.
        Raises: ValueError with view context when a selected image cannot decode.
        """
        metadata, images = {}, {}
        for role, buffer in self._buffers.items():
            frame = buffer.select(timestamp_ns)
            reason = self._missing_reason(buffer.topic, frame, available_topics)
            metadata[role] = frame_metadata(buffer.topic, frame, timestamp_ns, reason)
            if frame is None:
                continue
            images[role] = self._decode(role, buffer, frame)
            metadata[role]["file"] = side_image_filename(role)
        return metadata, images

    @staticmethod
    def _missing_reason(
        topic: str,
        frame: CameraFrame | None,
        available_topics: Collection[str] | None,
    ) -> str | None:
        """Distinguish an absent recorded channel from a missing fresh frame."""
        if frame is not None:
            return None
        if available_topics is not None and topic not in available_topics:
            return "missing_topic"
        return "no_fresh_frame"

    @staticmethod
    def _decode(role: str, buffer: CameraBuffer, frame: CameraFrame) -> bytes:
        """Normalize one selected image, preserving technical failure context."""
        try:
            return buffer.decode(frame)
        except (OSError, ValueError) as error:
            raise ValueError(
                f"Cannot decode side camera {role} ({buffer.topic}) "
                f"at source time {frame.source_ns}"
            ) from error
