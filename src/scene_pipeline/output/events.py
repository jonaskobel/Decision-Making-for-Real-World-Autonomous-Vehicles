"""Human-readable episode audit records; replay timing remains in nanoseconds."""

from collections.abc import Mapping
from datetime import datetime
from zoneinfo import ZoneInfo

from ..types import EpisodeEvent


TIME_ZONE = "Europe/Berlin"


def format_event_time(timestamp_ns: int) -> str:
    """Format recording time with millisecond precision without float rounding."""
    seconds, remainder = divmod(timestamp_ns, 1_000_000_000)
    date = datetime.fromtimestamp(seconds, ZoneInfo(TIME_ZONE))
    return f"{date:%Y-%m-%d %H:%M:%S}.{remainder // 1_000_000:03d}"


def event_record(event: EpisodeEvent) -> dict:
    """Describe leaf trigger states for this episode's anchor and its duration."""
    statuses = {}

    def collect(name, status, anchors, evidence):
        children = {
            key: value for key, value in evidence.items()
            if isinstance(value, Mapping) and value.get("status") in ("true", "false", "unknown")
        }
        if children:
            for child_name, child in children.items():
                collect(f"{name}.{child_name}", child["status"], child.get("anchors", ()), child)
        else:
            # A rule may still be true for another vehicle after this one leaves.
            if status == "true" and anchors and event.result.anchors:
                if not set(anchors).intersection(event.result.anchors):
                    status = "false"
            statuses[name] = status

    result = event.result
    collect(result.name, result.status, result.anchors, result.evidence)
    record = {
        "kind": event.kind,
        "key": event.key,
        "start_time": format_event_time(event.start_ns),
        "time": format_event_time(event.timestamp_ns),
        "time_zone": TIME_ZONE,
        "duration_ms": (event.timestamp_ns - event.start_ns) / 1_000_000,
        "status": result.status,
        "active_triggers": [name for name, status in statuses.items() if status == "true"],
        "inactive_triggers": [name for name, status in statuses.items() if status == "false"],
        "unknown_triggers": [name for name, status in statuses.items() if status == "unknown"],
        "evidence": result.evidence,
    }
    if event.kind == "confirmed":
        record["outcome"] = "confirmed"
    elif event.kind in ("cancelled", "incomplete"):
        record["outcome"] = "failed"
    return record
