"""Full-recording diagnostic replay using the ordinary extraction and trigger services."""

from contextlib import closing
from dataclasses import replace
from pathlib import Path
import math

from mcap.reader import make_reader

from scenes.config import PipelineConfig
from scenes.extraction.registry import default_registry
from scenes.io.bag_reader import BagReader
from scenes.io.scene_loader import load_scene
from scenes.pipeline import ScenePipeline
from scenes.state.sampling import build_context
from scenes.output.timeline import plot_timeline
from scenes.trigger.base import build_trigger_groups
from scenes.types import BagMessage, SceneSource, TimeFrame


class _TimelineReplay(ScenePipeline):
    """Evaluate raw groups on the shared replay clock without building samples."""

    def _evaluate(self, source, timestamp):
        """Observe existing group results; return no sample/episode events."""
        self.history.prune(timestamp)
        context = build_context(
            self.store.snapshot(timestamp), self.history, self.config
        )
        for group in self.groups:
            group.evaluate(context)
        return iter(())


class RosbagTimelinePlotter:
    """Read MCAPs once; plot control source, raw trigger activity and sample times.

    Args:
        config: Same PipelineConfig as sample generation; timeframe is ignored.
        registry: Optional same extractor registry as ScenePipeline.
        trigger_groups: Optional same custom groups as ScenePipeline.
        status_max_age_s: Receipt-age limit for periodic control/mode reports.
    Custom stateful registries/groups must support repeated replay.
    Times are integer Unix ns; the plot axis is seconds from recording start.
    load() replays triggers without cameras or disk exports. plot() does no IO.
    """

    CONTROL = "/vehicle/status/control_mode"
    # Prefer periodic gate state: it also supplies the state at the clip start.
    OPERATIONS = (
        "/control/vehicle_cmd_gate/operation_mode",
        "/system/operation_mode/state",
        "/api/operation_mode/state",
    )
    COLORS = {
        "Autonomous": "#2878b5",
        "Remote": "#f28e2b",
        "Manual": "#9467bd",
        "Local": "#17becf",
        "STOP": "#7f7f7f",
        "Transition": "#e3b52b",
        "Autoware · unknown source": "#a8bdd0",
        "Partial autonomy · steering": "#74a9cf",
        "Partial autonomy · velocity": "#a6bddb",
        "Disengaged": "#bc8080",
        "Not ready": "#bdbdbd",
        "Control disabled": "#bdbdbd",
        "Unknown": "#dddddd",
        "Trigger active": "#2ca02c",
        "Trigger inactive": "#eeeeee",
        "Trigger unknown": "#bdbdbd",
    }

    class _ObservedRegistry:
        """Observe existing ego-motion updates without extracting or decoding twice."""

        def __init__(self, registry, record_speed):
            self.registry, self.record_speed = registry, record_speed

        def __getattr__(self, name):
            return getattr(self.registry, name)

        def extract(self, message):
            updates = self.registry.extract(message)
            for update in updates:
                if update.channel == "ego.motion":
                    self.record_speed(update)
            return updates

    class _ObservedGroup:
        """Delegate a group's result unchanged; record only status/anchor changes."""

        def __init__(self, group, record):
            self.group, self.record = group, record

        def __getattr__(self, name):
            return getattr(self.group, name)

        def evaluate(self, context):
            result = self.group.evaluate(context)
            self.record(self.group.name, context.state.timestamp_ns, result)
            return result

    def __init__(
        self,
        config: PipelineConfig | None = None,
        *,
        registry=None,
        trigger_groups=None,
        status_max_age_s: float = 0.5,
    ):
        if not math.isfinite(status_max_age_s) or status_max_age_s < 1e-9:
            raise ValueError("status_max_age_s must be finite and at least 1 ns")
        self.config = replace(
            config if config is not None else PipelineConfig(),
            timeframe=TimeFrame(),
            require_camera=False,
            camera_topic="",
        )
        self.registry = registry if registry is not None else default_registry()
        self.groups = (
            tuple(trigger_groups)
            if trigger_groups is not None
            else build_trigger_groups(self.config)
        )
        self.status_max_age_ns = int(status_max_age_s * 1_000_000_000)
        self.loaded = False
        self.speed_records = []

    def load(self, source, *, config_path: str | Path | None = None):
        """Replay an alias, MCAP file/directory/list or SceneSource; return self.

        Uses all configured trigger evaluations, including after confirmation.
        Stores compact intervals, not camera images or complete object histories.
        A failed load invalidates the previous recording. Reader errors propagate.
        """
        self.loaded = False
        self.source = (
            source
            if isinstance(source, SceneSource)
            else load_scene(source, config_path)
        )
        self.recording_start_ns, self.end_ns = self._bounds(self.source)
        self.start_ns = self.recording_start_ns
        if self.start_ns >= self.end_ns:
            raise ValueError("Recording must have a positive duration")
        reader = BagReader(self.source)
        available = reader.topics()
        self.operation_topic = next(
            (t for t in self.OPERATIONS if t in available), None
        )
        mode_topics = tuple(
            t for t in (self.CONTROL, self.operation_topic) if t in available
        )
        registry = self.registry
        selected = tuple(
            t for t in dict.fromkeys((*registry.topics, *mode_topics)) if t in available
        )
        self.trigger_changes = {g.name: [] for g in self.groups}
        self.mode_records = []
        self.speed_records = []
        observed = tuple(
            self._ObservedGroup(g, self._record_trigger) for g in self.groups
        )
        # Same replay, freshness, geometry and trigger logic; no image decoding/plots.
        replay = _TimelineReplay(
            self.config,
            registry=self._ObservedRegistry(registry, self._record_speed),
            trigger_groups=observed,
            plots=False,
        )
        with closing(reader.iter_messages(selected, TimeFrame())) as messages:
            with closing(
                replay.iter_from_messages(
                    self.source, self._observe_modes(messages, mode_topics)
                )
            ) as samples:
                for _ in samples:
                    pass
        self.control_intervals = self._control_intervals()
        self.trigger_intervals = self._trigger_intervals()
        self.loaded = True
        return self

    @staticmethod
    def _bounds(source: SceneSource) -> tuple[int, int]:
        """Read full-scene bounds from indexed MCAP summaries, across all parts."""
        bounds = []
        for path in source.paths:
            with path.open("rb") as stream:
                summary = make_reader(stream).get_summary()
                if summary is None or summary.statistics is None:
                    raise ValueError(f"MCAP summary with statistics is missing: {path}")
                if summary.statistics.message_count:
                    bounds.append(
                        (
                            summary.statistics.message_start_time,
                            summary.statistics.message_end_time,
                        )
                    )
        if not bounds:
            raise ValueError("Recording contains no messages")
        return min(a for a, _ in bounds), max(b for _, b in bounds)

    def _observe_modes(self, messages, mode_topics):
        """Keep small status tuples and pass every envelope to the existing replay."""
        last_time = None
        for message in messages:
            last_time = message.received_ns
            if message.topic in mode_topics:
                data = message.data
                value = (
                    (int(data.mode),)
                    if message.topic == self.CONTROL
                    else (
                        int(data.mode),
                        bool(data.is_autoware_control_enabled),
                        bool(data.is_in_transition),
                    )
                )
                self.mode_records.append((message.received_ns, message.topic, value))
            yield message
        # Unregistered clock tick: only advance existing timers to the known bag end.
        # No sensor/control data is fabricated; the clock never exceeds the bag end.
        clock_ns = self.end_ns - 1
        if last_time is None or last_time < clock_ns:
            yield BagMessage("__timeline_clock__", "", clock_ns, 0, None)

    def _record_speed(self, update) -> None:
        """Keep fresh planar ego speed (m/s) and both timestamps; invalid values are gaps."""
        if not self.start_ns <= update.received_ns <= self.end_ns:
            return
        source_ns = update.source_ns
        fresh = source_ns is None or 0 <= update.received_ns - source_ns <= int(
            self.config.max_age_s * 1e9
        )
        speed_mps = math.hypot(
            float(update.data.velocity[0]), float(update.data.velocity[1])
        )
        value = speed_mps if fresh and math.isfinite(speed_mps) else None
        self.speed_records.append((update.received_ns, value, source_ns))

    def _record_trigger(self, name, timestamp_ns, result):
        """Keep raw TRUE/FALSE/UNKNOWN and full track IDs, including anchor changes."""
        changes = self.trigger_changes[name]
        value = (result.status, tuple(sorted(result.anchors)))
        if not changes or changes[-1][1:] != value:
            changes.append((timestamp_ns, *value))

    def _control_label(self, latest, time_ns):
        """Combine physical vehicle mode with source selection, without assuming autonomy."""
        control = latest.get(self.CONTROL)
        if control is None or time_ns - control[0] > self.status_max_age_ns:
            return "Unknown"
        code = control[1][0]
        vehicle_labels = {
            4: "Manual",
            2: "Partial autonomy · steering",
            3: "Partial autonomy · velocity",
            5: "Disengaged",
            6: "Not ready",
        }
        if code != 1:
            return vehicle_labels.get(code, "Unknown")
        operation = latest.get(self.operation_topic)
        if operation is None:
            return "Autoware · unknown source"
        if (
            self.operation_topic == self.OPERATIONS[0]
            and time_ns - operation[0] > self.status_max_age_ns
        ):
            return "Autoware · unknown source"
        mode, enabled, transition = operation[1]
        if not enabled:
            return "Control disabled"
        if transition:
            return "Transition"
        return {1: "STOP", 2: "Autonomous", 3: "Local", 4: "Remote"}.get(
            mode, "Unknown"
        )

    @staticmethod
    def _append_interval(intervals, start_ns, end_ns, label):
        """Merge adjacent equal states into integer-ns half-open intervals."""
        if end_ns <= start_ns:
            return
        if intervals and intervals[-1][1] == start_ns and intervals[-1][2] == label:
            intervals[-1] = (intervals[-1][0], end_ns, label)
        else:
            intervals.append((start_ns, end_ns, label))

    def _control_intervals(self):
        """Sweep messages plus watchdog expirations; missing periodic data stays visible."""
        points = {self.start_ns, self.end_ns}
        periodic = {self.CONTROL, self.OPERATIONS[0]}
        for timestamp, topic, _ in self.mode_records:
            points.add(max(self.start_ns, min(timestamp, self.end_ns)))
            if topic in periodic:
                points.add(
                    max(
                        self.start_ns,
                        min(timestamp + self.status_max_age_ns + 1, self.end_ns),
                    )
                )
        ordered = sorted(points)
        intervals, latest, index = [], {}, 0
        for start, end in zip(ordered, ordered[1:]):
            while (
                index < len(self.mode_records) and self.mode_records[index][0] <= start
            ):
                timestamp, topic, value = self.mode_records[index]
                latest[topic] = (timestamp, value)
                index += 1
            self._append_interval(
                intervals, start, end, self._control_label(latest, start)
            )
        return intervals

    def _trigger_intervals(self):
        """Create parallel rows per group/track; UNKNOWN never means inactive."""
        rows = {}
        for name, changes in self.trigger_changes.items():
            anchors = sorted(
                {
                    a
                    for _, status, ids in changes
                    if status == "true"
                    for a in (ids or ("Scene",))
                }
            )
            for anchor in anchors or [None]:
                intervals = []
                row = name if anchor is None else f"{name} · {anchor}"
                for i, (timestamp, status, ids) in enumerate(changes):
                    end = changes[i + 1][0] if i + 1 < len(changes) else self.end_ns
                    active = status == "true" and anchor in (ids or ("Scene",))
                    label = (
                        "Trigger unknown"
                        if status == "unknown"
                        else "Trigger active" if active else "Trigger inactive"
                    )
                    self._append_interval(
                        intervals,
                        max(timestamp, self.start_ns),
                        min(end, self.end_ns),
                        label,
                    )
                first = intervals[0][0] if intervals else self.end_ns
                if first > self.start_ns:
                    if intervals and intervals[0][2] == "Trigger unknown":
                        intervals[0] = (
                            self.start_ns,
                            intervals[0][1],
                            "Trigger unknown",
                        )
                    else:
                        intervals.insert(0, (self.start_ns, first, "Trigger unknown"))
                rows[row] = intervals
        return rows

    def plot(self, sample_timestamps_ns=(), *, row_height_px=25, speed_height_px=60):
        """Render loaded data with explicit sample markers, without rereading the bag.

        Args: timestamps are absolute integer Unix ns; heights use CSS pixels.
        Returns: Plotly figure. Speed height must be 1..75 px (about 2 cm).
        """
        return plot_timeline(
            self,
            sample_timestamps_ns,
            row_height_px=row_height_px,
            speed_height_px=speed_height_px,
        )
