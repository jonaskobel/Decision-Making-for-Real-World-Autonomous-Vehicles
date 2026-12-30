"""Small conversion helpers shared by explicitly typed extractors."""

import numpy as np

from ..types import BagMessage, ChannelUpdate


def array(values, width: int | None = None, dtype=float) -> np.ndarray:
    """Create an immutable array.

    Args: values are numeric/string values; width fixes trailing dimension;
        dtype is the NumPy storage type.
    Returns: Read-only NumPy array, including correctly shaped empty inputs.
    """
    result = np.asarray(values, dtype=dtype)
    if width is not None:
        result = result.reshape(-1, width)
    result.setflags(write=False)
    return result


def xyz(value) -> tuple[float, float, float]:
    """Read vector fields. Args: value has x/y/z. Returns: XYZ tuple."""
    return (float(value.x), float(value.y), float(value.z))


def xyzw(value) -> tuple[float, float, float, float]:
    """Read quaternion. Args: value has x/y/z/w. Returns: XYZW tuple."""
    return (*xyz(value), float(value.w))


def stamp(value) -> int:
    """Convert ROS time. Args: value has sec/nanosec. Returns: Integer nanoseconds."""
    return int(value.sec) * 1_000_000_000 + int(value.nanosec)


def number(value) -> int:
    """Decode ROS uint8. Args: value is int or one byte. Returns: Python int."""
    return value[0] if isinstance(value, bytes) else int(value)


def update(
    channel: str, message: BagMessage, data, persistent: bool = False
) -> ChannelUpdate:
    """Build common metadata.

    Args: channel identifies output; message is the source; data is payload;
        persistent identifies static/calibration information.
    Returns: ChannelUpdate with original source and receipt timestamps.
    """

    header = getattr(message.data, "header", None)
    timestamp = getattr(header, "stamp", getattr(message.data, "stamp", None))

    return ChannelUpdate(
        channel,
        message.received_ns,
        stamp(timestamp) if timestamp is not None else None,
        getattr(header, "frame_id", ""),
        data,
        message.topic,
        persistent,
    )
