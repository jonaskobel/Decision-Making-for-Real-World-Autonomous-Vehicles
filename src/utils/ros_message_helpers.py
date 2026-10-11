from typing import Any


def timestamp_ns_from_message(message: Any) -> int:
    """Extracting Timestamp of ros messages."""

    header = getattr(message, "header", None)

    if header is not None and hasattr(header, "stamp"):
        stamp = header.stamp
    elif hasattr(message, "stamp"):
        stamp = message.stamp
    else:
        raise AttributeError(
            f"{type(message).__name__} has no timestamp " "No'header.stamp' or 'stamp'."
        )

    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def ns_to_timestamp(ns: int) -> str:

    import pandas as pd

    return pd.Timestamp(ns, unit="ns", tz="UTC").isoformat(
        sep=" ", timespec="nanoseconds"
    )


def timestamp_to_ns(timestamp: str) -> int:
    import pandas as pd

    return pd.Timestamp(timestamp).value
