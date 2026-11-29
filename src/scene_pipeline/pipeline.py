"""Orchestrate streaming, episodes and causal decision-time samples."""

from contextlib import closing
from dataclasses import replace
from itertools import groupby
from collections.abc import Iterator

from .config import PipelineConfig
from .types import BagMessage, ChannelUpdate, SceneSource, SceneWindow, LLMSample, TimeFrame
from .io.scene_loader import load_scene
from .io.bag_reader import BagReader
from .io.camera import CameraBuffer, CameraInfoExtractor
from .io.camera_views import CameraViews
from .extraction.registry import default_registry
from .state.store import StateStore
from .state.history import TrackHistory
from .state.scene_history import SceneHistory
from .state.window import WindowBuffer
from .state.sampling import build_context
from .trigger.base import build_trigger_groups
from .trigger.episodes import EpisodeManager
from .trigger.serialization import describe_rule
from .analysis.ego_path import EgoPathAnalyzer
from .output.sample import SampleBuilder
from .output.events import event_record


class ScenePipeline:
    """End-to-end causal sample selection.

    Args:
        config: Hyperparameters and optional time bounds.
        registry: Explicit extractor registry, or default producers.
        trigger_groups: OR alternatives, or groups built in trigger/base.py.
        map_provider: Optional semantic map integration.
        plots: Whether to create both Plotly figures.
    """

    def __init__(
        self,
        config: PipelineConfig | None = None,
        registry=None,
        trigger_groups=None,
        map_provider=None,
        plots: bool = True,
    ):
        """Wire services.

        Args: See class documentation.
        Returns: None. Dependencies are explicit and reusable across recordings.
        """

        self.config = config or PipelineConfig()
        self.registry = registry or default_registry()
        if registry is None and self.config.camera_info_topic:
            self.registry.register(CameraInfoExtractor(self.config.camera_info_topic))

        self.groups = (
            tuple(trigger_groups)
            if trigger_groups is not None
            else build_trigger_groups(self.config)
        )

        if not self.groups or len({g.name for g in self.groups}) != len(self.groups):
            raise ValueError("Supply nonempty groups with unique names")

        self.required = tuple(
            dict.fromkeys(c for group in self.groups for c in group.requires)
        )

        self.registry.validate(self.required)
        self.analyzer = EgoPathAnalyzer(self.config, map_provider)
        self.builder = SampleBuilder(self.config, plots)
        self.events = []
        self.run_metadata = {}
        self._reset()

    def _reset(self) -> None:
        """Reset recording-local state. Returns: None; configuration remains unchanged."""

        cfg = self.config
        self.store = StateStore(max(cfg.max_age_s, cfg.observation_duration_s) + 1)
        self.history = TrackHistory(cfg.history_s, cfg.max_age_s)
        self.windows = WindowBuffer()
        self.episodes = EpisodeManager(cfg.observation_duration_s, cfg.rearm_duration_s)
        self.camera = CameraBuffer(cfg.camera_topic, cfg.camera_max_age_s)
        self.side_cameras = CameraViews(cfg.side_camera_topics, cfg.camera_max_age_s)
        self.scene_history = SceneHistory(
            cfg.history_s, cfg.sample_context.history_interval_s,
            cfg.sample_context.history_max_snapshots,
        )
        self.events = []
        self._next_tick = None
        self._last_time = None
        self.message_count = 0

    def iter_samples(self, source, config_path=None) -> Iterator[LLMSample]:
        """Process an entire recording unless timeframe is configured.

        Args: source is SceneSource, file(s), or alias; config_path resolves aliases.
        Yields: Confirmed LLMSample objects. Exhaust or close the generator to release files.
        """
        source, reader, topics = self._prepare_recording(source, config_path)
        with closing(reader.iter_messages(topics, self.config.timeframe)) as messages:
            yield from self.iter_from_messages(source, messages)

    def plot_timeline(
        self, source, sample_timestamps_ns=(), *, config_path=None,
        row_height_px=25, speed_height_px=60,
    ):
        """Build one full-Rosbag overview in an independent camera-free replay.

        Args: source/config_path resolve as in iter_samples(); sample_timestamps_ns
            contains only actual sample decision times (integer Unix ns).
            Heights are CSS pixels; the speed strip accepts 1..75 px.
        Returns: Plotly figure with control, raw trigger activity and ego speed.
        The configured timeframe is ignored for this diagnostic overview. One
        additional full read is performed per call; this instance's replay state
        and sample facts are preserved. Custom registries/groups must be reusable,
        as for sample_at(). No samples or images are built during the replay.
        """
        from .timeline import RosbagTimelinePlotter

        timeline = RosbagTimelinePlotter(
            self.config, registry=self.registry, trigger_groups=self.groups,
        ).load(source, config_path=config_path)
        return timeline.plot(sample_timestamps_ns, row_height_px=row_height_px,
                             speed_height_px=speed_height_px)

    def sample_at(
        self, source, *, timestamp_ns: int, config_path=None
    ) -> LLMSample | None:
        """Replay a recording to an explicit inclusive decision time.

        Args:
            source: SceneSource, file(s), or alias, as for iter_samples().
            timestamp_ns: Nonnegative integer receipt/Unix time in nanoseconds.
            config_path: Optional scene-alias configuration path.
        Returns:
            A normal LLMSample, or None when a required fresh image is missing.
            No files are written and this instance's replay state is preserved.
        Raises:
            ValueError: Invalid timestamp, empty selected stream, or target outside
                its first/last receipt times. Source and extraction errors propagate.

        The configured timeframe is ignored. Registry, trigger groups and map
        provider are reused; custom stateful services must support repeated replay.
        """
        if type(timestamp_ns) is not int or timestamp_ns < 0:
            raise ValueError("timestamp_ns must be nonnegative integer nanoseconds")

        replay = ScenePipeline(
            replace(self.config, timeframe=TimeFrame()),
            registry=self.registry,
            trigger_groups=self.groups,
            map_provider=self.analyzer.map_provider,
            plots=self.builder.plots,
        )
        source, reader, topics = replay._prepare_recording(source, config_path)
        with closing(reader.iter_messages(topics, replay.config.timeframe)) as messages:
            window = replay._window_at(messages, timestamp_ns)
            analysis = replay.analyzer.analyze(window, replay.history)
            return replay.builder.build(
                source, window, analysis, replay.camera, replay.run_metadata,
                snapshots=replay.scene_history.snapshots(timestamp_ns),
                side_cameras=replay.side_cameras,
            )

    def _prepare_recording(self, source, config_path=None):
        """Resolve input and inspect selected topics for either sampling mode.

        Args: source/config_path have the public entry points' meaning.
        Returns: (SceneSource, BagReader, selected topic tuple); sets run metadata.
        """
        if not isinstance(source, SceneSource):
            source = load_scene(source, config_path)

        reader = BagReader(source)
        available = reader.topics()
        selected = tuple(
            dict.fromkeys((
                *self.registry.topics, self.config.camera_topic,
                *self.config.side_camera_topics.values(),
            ))
        )
        self.run_metadata = {
            "recorded_types": {t: available[t] for t in selected if t in available},
            "missing_topics": [t for t in selected if t not in available],
            "trigger_groups": [describe_rule(group) for group in self.groups],
        }
        topics = tuple(t for t in selected if t in available)
        return source, reader, topics

    def _window_at(
        self, messages: Iterator[BagMessage], timestamp_ns: int
    ) -> SceneWindow:
        """Build an eventless window on a fresh replay instance without triggers.

        Args: messages is chronological; timestamp_ns is the inclusive cutoff.
        Returns: Window with bounded plot history and full-prefix state/history.
        Raises: ValueError if the stream is empty, unordered, or misses the target.
        """
        start_ns = None
        last_ns = None
        updates = []
        cutoff_ns = timestamp_ns - int(self.config.observation_duration_s * 1e9)
        for message in messages:
            received_ns = message.received_ns
            if message.topic in self.config.side_camera_topics.values():
                if received_ns <= timestamp_ns:
                    self.side_cameras.add(message)
                continue
            if last_ns is not None and received_ns < last_ns:
                raise ValueError("Message stream is not ordered by receipt time")
            if start_ns is None:
                start_ns = received_ns
            last_ns = received_ns
            if received_ns > timestamp_ns:
                break
            extracted = self._consume(message)
            updates.extend(item for item in extracted if item.received_ns >= cutoff_ns)

        if start_ns is None or not start_ns <= timestamp_ns <= last_ns:
            raise ValueError("timestamp_ns is outside the selected message stream")

        self.history.prune(timestamp_ns)
        return SceneWindow(
            max(start_ns, cutoff_ns), timestamp_ns, tuple(updates),
            self.store.snapshot(timestamp_ns),
        )

    def iter_from_messages(
        self, source: SceneSource, messages: Iterator[BagMessage]
    ) -> Iterator[LLMSample]:
        """Run the same engine on a supplied chronological stream.

        Args: source supplies sample provenance; messages are decoded envelopes.
        Yields: Samples. Pre-start messages warm context; post-end messages are excluded.
        """

        self._reset()
        self.run_metadata.setdefault(
            "trigger_groups", [describe_rule(group) for group in self.groups]
        )

        for timestamp, batch in groupby(messages, key=message_time):
            batch = tuple(batch)
            if all(message.topic in self.config.side_camera_topics.values() for message in batch):
                for message in batch:
                    self.side_cameras.add(message)
                continue
            if self._last_time is not None and timestamp < self._last_time:
                raise ValueError("Message stream is not ordered by receipt time")

            if (
                self.config.timeframe.end_ns is not None
                and timestamp >= self.config.timeframe.end_ns
            ):
                break

            yield from self._advance_timers(source, timestamp)
            changed = set()
            for message in batch:
                changed.update(item.channel for item in self._consume(message))

            self._last_time = timestamp
            if not self._inside_window(timestamp):
                continue

            due = self._next_tick is None or timestamp >= self._next_tick
            deadline = self.episodes.next_deadline_ns

            if due or changed.intersection(self.required) or deadline == timestamp:
                yield from self._evaluate(source, timestamp)

            if due:
                self._next_tick = timestamp + int(self.config.tick_s * 1e9)

        if self._last_time is not None:
            for event in self.episodes.finish(self._last_time):
                self._record_event(event)
                self.windows.discard(event.key)

    def _inside_window(self, timestamp: int) -> bool:
        """Check lower time bound.

        Args: timestamp is receipt time.
        Returns: Whether trigger evaluation is enabled.
        """

        start = self.config.timeframe.start_ns
        return start is None or timestamp >= start

    def _consume(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Apply one decoded message.

        Args: message is a chronological envelope.
        Returns: The extracted updates, shared with state, history and windows.
        """

        if message.topic in self.config.side_camera_topics.values():
            self.side_cameras.add(message)
            return ()
        self.message_count += 1
        if message.topic == self.config.camera_topic:
            self.camera.add(message)

        try:
            updates = self.registry.extract(message)

        except Exception as error:
            raise ValueError(
                f"Extraction failed for {message.topic} at {message.received_ns}"
            ) from error

        for item in updates:
            self.store.update(item)
            self.history.update(item)
            self.windows.append(item)
        self.scene_history.observe(self.store.snapshot(message.received_ns))
        return updates

    def _advance_timers(
        self, source: SceneSource, before_ns: int
    ) -> Iterator[LLMSample]:
        """Evaluate timer instants strictly before the next message batch.

        Args: source supplies provenance; before_ns is the next receipt time.
        Yields: Samples based only on previously consumed messages.
        """

        if self._next_tick is None:
            return

        while self._next_tick < before_ns:
            deadline = self.episodes.next_deadline_ns
            timestamp = (
                min(self._next_tick, deadline)
                if deadline is not None
                else self._next_tick
            )
            if self._inside_window(timestamp):
                yield from self._evaluate(source, timestamp)

            if timestamp == self._next_tick:
                self._next_tick += int(self.config.tick_s * 1e9)

        deadline = self.episodes.next_deadline_ns
        if deadline is not None and deadline < before_ns:
            yield from self._evaluate(source, deadline)

    def _evaluate(self, source: SceneSource, timestamp: int) -> Iterator[LLMSample]:
        """Evaluate shared context and handle episode transitions.

        Args: source identifies input; timestamp is the causal evaluation time.
        Yields: Samples from newly confirmed episodes only.
        """

        self.history.prune(timestamp)
        state = self.store.snapshot(timestamp)
        context = build_context(state, self.history, self.config)
        results = tuple(group.evaluate(context) for group in self.groups)
        events = self.episodes.update(timestamp, results)

        for event in events:
            self._record_event(event)
            if event.kind == "started":
                self.windows.start(event, state)

            elif event.kind in ("cancelled", "incomplete"):
                self.windows.discard(event.key)

            elif event.kind == "confirmed":
                window = self.windows.finish(event, state)
                analysis = self.analyzer.analyze(window, self.history)
                sample = self.builder.build(
                    source, window, analysis, self.camera, self.run_metadata,
                    snapshots=self.scene_history.snapshots(timestamp),
                    side_cameras=self.side_cameras,
                )
                if sample is not None:
                    yield sample

                else:
                    skipped = event_record(event)
                    skipped.update(
                        kind="sample_skipped", outcome="failed",
                        reason="missing_fresh_camera",
                    )
                    self.events.append(skipped)

    def _record_event(self, event) -> None:
        """Append audit evidence.

        Args: event is a lifecycle transition.
        Returns: None.
        """

        self.events.append(event_record(event))


def message_time(message: BagMessage) -> int:
    """Read the grouping key. Args: message is an envelope. Returns: Receipt ns."""

    return message.received_ns
