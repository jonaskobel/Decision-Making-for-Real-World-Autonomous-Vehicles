from typing import Any

class RosMessageUtils:

    @staticmethod
    def timestamp_ns(message: Any) -> int:
        """Extracting Timestamp of ros messages."""

        header = getattr(message, "header", None)

        if header is not None and hasattr(header, "stamp"):
            stamp = header.stamp
        elif hasattr(message, "stamp"):
            stamp = message.stamp
        else:
            raise AttributeError(
                f"{type(message).__name__} has no timestamp "
                "No'header.stamp' or 'stamp'."
            )

        return (
            int(stamp.sec) * 1_000_000_000
            + int(stamp.nanosec)
        )
    
