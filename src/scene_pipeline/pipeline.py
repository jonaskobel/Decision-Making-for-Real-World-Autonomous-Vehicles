"""Simple orchestration of streaming, episodes and confirmed sample creation."""

from contextlib import closing
from itertools import groupby
from collections.abc import Iterator

from .config import PipelineConfig
from .types import BagMessage, SceneSource, LLMSample
from .io.scene_loader import load_scene
from .io.bag_reader import BagReader
from .io.camera import CameraBuffer, CameraInfoExtractor
from .extraction.registry import default_registry
from .state.store import StateStore
from .state.history import TrackHistory
from .state.window import WindowBuffer
from .state.sampling import build_context
from .trigger.base import build_trigger_groups
from .trigger.episodes import EpisodeManager
from .trigger.serialization import describe_rule
from .analysis.ego_path import EgoPathAnalyzer
from .output.sample import SampleBuilder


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
        self.events = []
        self._next_tick = None
        self._last_time = None
        self.message_count = 0

    def iter_samples(self, source, config_path=None) -> Iterator[LLMSample]:
        """Process an entire recording unless timeframe is configured.

        Args: source is SceneSource, file(s), or alias; config_path resolves aliases.
        Yields: Confirmed LLMSample objects. Exhaust or close the generator to release files.
        """
        if not isinstance(source, SceneSource):
            source = load_scene(source, config_path)
        reader = BagReader(source)
        available = reader.topics()
        selected = tuple(
            dict.fromkeys((*self.registry.topics, self.config.camera_topic))
        )
        self.run_metadata = {
            "recorded_types": {t: available[t] for t in selected if t in available},
            "missing_topics": [t for t in selected if t not in available],
            "trigger_groups": [describe_rule(group) for group in self.groups],
        }
        topics = tuple(t for t in selected if t in available)
        with closing(reader.iter_messages(topics, self.config.timeframe)) as messages:
            yield from self.iter_from_messages(source, messages)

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
                changed.update(self._consume(message))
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

    def _consume(self, message: BagMessage) -> set[str]:
        """Apply one decoded message.

        Args: message is a chronological envelope.
        Returns: Changed channel names.
        """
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
        return {item.channel for item in updates}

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
                    source, window, analysis, self.camera, self.run_metadata
                )
                if sample is not None:
                    yield sample
                else:
                    self.events.append(
                        {
                            "kind": "sample_skipped",
                            "key": event.key,
                            "time_ns": str(timestamp),
                            "reason": "missing_fresh_camera",
                        }
                    )

    def _record_event(self, event) -> None:
        """Append audit evidence.

        Args: event is a lifecycle transition.
        Returns: None.
        """
        self.events.append(
            {
                "kind": event.kind,
                "key": event.key,
                "start_ns": str(event.start_ns),
                "time_ns": str(event.timestamp_ns),
                "status": event.result.status,
                "evidence": event.result.evidence,
            }
        )


def message_time(message: BagMessage) -> int:
    """Read the grouping key. Args: message is an envelope. Returns: Receipt ns."""
    return message.received_ns
