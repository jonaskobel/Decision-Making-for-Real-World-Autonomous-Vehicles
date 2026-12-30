"""Synthetic causal recordings for tests; no legacy imports or external data."""

from pathlib import Path
from types import SimpleNamespace
from io import BytesIO

import numpy as np
from PIL import Image

from scenes.types import BagMessage, ChannelUpdate, EgoMotion, ObjectBatch
from scenes.extraction.helpers import array


class SyntheticExtractor:
    """Test producer. Args: None; envelopes already contain typed channel updates."""

    topics = ("/synthetic",)
    provides = ("ego.motion", "ego.gear", "objects.tracked", "extra.context")

    def extract(self, message):
        """Forward fixtures. Args: message contains updates. Returns: Update tuple."""
        return message.data


def ego_update(time_ns: int, speed: float = 0.0, source_ns=None) -> ChannelUpdate:
    """Build an ego observation.

    Args: time_ns is receipt time; speed is m/s; source_ns optionally differs.
    Returns: Ego channel update in map/base_link.
    """
    motion = EgoMotion(
        array([0, 0, 0]),
        array([0, 0, 0, 1]),
        array([speed, 0, 0]),
        array([0, 0, 0]),
        "base_link",
        array(np.zeros(36)),
        array(np.zeros(36)),
    )
    return ChannelUpdate(
        "ego.motion",
        time_ns,
        time_ns if source_ns is None else source_ns,
        "map",
        motion,
        "/synthetic",
    )


def object_update(
    time_ns: int,
    positions=((15.0, 0.0, 0.0),),
    speeds=None,
    identities=None,
    source_ns=None,
    frame="map",
    labels=None,
) -> ChannelUpdate:
    """Build a compact object batch.

    Args: time_ns is receipt; positions/speeds/identities align; source_ns overrides
        measurement time; frame is geometry frame; labels are optional class enums.
    Returns: Object channel update with empty predictions and footprints.
    """
    n = len(positions)
    identities = (
        identities if identities is not None else [f"track-{i}" for i in range(n)]
    )
    speeds = speeds if speeds is not None else [0.0] * n
    labels = labels if labels is not None else [1] * n
    batch = ObjectBatch(
        array(identities, dtype="U36"),
        array(positions, 3),
        array([[0, 0, 0, 1]] * n, 4),
        array([[speed, 0, 0] for speed in speeds], 3),
        array([[4.0, 2.0, 1.5]] * n, 3),
        array(labels, dtype="int64"),
        array(range(n + 1), dtype="int64"),
        array([[label, 1.0] for label in labels], 2),
        array([], dtype="int64"),
        array([0], dtype="int64"),
        array([], dtype="int64"),
        array([]),
        array([], 3),
        array([], 4),
        array([0] * (n + 1), dtype="int64"),
        array([], 3),
        {},
    )
    return ChannelUpdate(
        "objects.tracked",
        time_ns,
        time_ns if source_ns is None else source_ns,
        frame,
        batch,
        "/synthetic",
    )


def camera_message(
    time_ns: int, topic: str, source_ns: int | None = None
) -> BagMessage:
    """Build a real compressed image envelope.

    Args: time_ns/topic identify receipt; source_ns optionally differs.
    Returns: BagMessage carrying a tiny JPEG.
    """
    target = BytesIO()
    Image.new("RGB", (64, 32), "#4d7899").save(target, "JPEG")
    source = time_ns if source_ns is None else source_ns
    stamp = SimpleNamespace(sec=source // 1_000_000_000, nanosec=source % 1_000_000_000)
    message = SimpleNamespace(
        header=SimpleNamespace(stamp=stamp, frame_id="camera"),
        data=target.getvalue(),
        format="jpeg",
    )
    return BagMessage(topic, "sensor_msgs/msg/CompressedImage", time_ns, 0, message)


def recording(seconds: float, camera_topic: str | None = None, moving_after=None):
    """Yield synthetic 10Hz measurements.

    Args: seconds is duration; camera_topic enables images; moving_after switches speed.
    Yields: Ordered BagMessage instances with a standing or departing vehicle.
    """
    origin = 10_000_000_000
    for index in range(round(seconds * 10) + 1):
        time = origin + index * 100_000_000
        speed = 3.0 if moving_after is not None and index / 10 >= moving_after else 0.0
        updates = (
            ego_update(time),
            object_update(time, speeds=[speed]),
            ChannelUpdate("ego.gear", time, time, "", {"name": "DRIVE", "code": 2}),
        )
        yield BagMessage("/synthetic", "synthetic", time, index, updates)
        if camera_topic:
            yield camera_message(time, camera_topic)
