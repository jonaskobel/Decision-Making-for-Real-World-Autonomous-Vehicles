"""Parse user-supplied recording times without losing nanosecond precision."""

from datetime import datetime, timezone
import re
from zoneinfo import ZoneInfo

from .scene_loader import parse_time


def parse_manual_timestamp(value: str | int, time_zone: str = "Europe/Berlin") -> int:
    """Resolve integer ns, ISO times or local times with optional AM/PM.

    Args: value is an absolute recording time; time_zone applies without an offset.
    Returns: Unix nanoseconds, preserving up to nine fractional digits.
    Raises: ValueError for invalid, ambiguous or nonexistent local wall times.
    """
    if type(value) is int:
        return value
    if not isinstance(value, str):
        raise ValueError("Timestamp must be a date/time string or integer nanoseconds")
    text = value.strip()
    if text.lstrip("-").isdigit():
        return int(text)
    match = re.fullmatch(
        r"(.+[T ])(\d{1,2})(:\d{2}:\d{2}(?:\.\d{1,9})?)\s+(AM|PM)",
        text, re.IGNORECASE,
    )
    if match:
        prefix, hour, rest, period = match.groups()
        if not 1 <= int(hour) <= 12:
            raise ValueError("AM/PM hours must be between 1 and 12")
        hour = int(hour) % 12 + (12 if period.upper() == "PM" else 0)
        text = f"{prefix}{hour:02d}{rest}"

    date = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if date.tzinfo is not None:
        return parse_time(text)

    zone = ZoneInfo(time_zone)
    local = date.replace(tzinfo=zone)
    round_trip = local.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
    if round_trip != date:
        raise ValueError(f"Nonexistent local timestamp in {time_zone}; supply a UTC offset")
    if local.utcoffset() != local.replace(fold=1).utcoffset():
        raise ValueError(f"Ambiguous local timestamp in {time_zone}; supply a UTC offset")
    return parse_time(f"{text}{local:%z}")
