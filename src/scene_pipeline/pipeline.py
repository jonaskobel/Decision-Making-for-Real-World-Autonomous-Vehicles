"""Simple orchestration of streaming, episodes and confirmed sample creation."""

from contextlib import closing
from dataclasses import replace
from .followup import FollowupSequence, RollingObservation
from itertools import groupby
from collections.abc import Iterator

from .config import PipelineConfig, ManualTimestampConfig
from .types import BagMessage, SceneSource, LLMSample, TimeFrame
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
from .output.events import event_record


class ScenePipeline:
    """End-to-end causal sample selection.

    Args:
        config: Hyperparameters and optional time bounds.
        registry: Explicit extractor registry, or default producers.
        trigger_groups: OR alternatives, or groups built in trigger/base.py.
        map_provider: Optional semantic map integration.
        plots: Whether to create both Plotly figures.
        on_sample: Optional synchronous persistence/inference callback returning a
            validated recommendation, a mapping of branch IDs to recommendations,
            or None; required when follow-up is enabled.
    """

    def __init__(
        self,
        config: PipelineConfig | None = None,
        registry=None,
        trigger_groups=None,
        map_provider=None,
        plots: bool = True,
        on_sample=None,
    ):
        """Wire services.

        Args: See class documentation.
        Returns: None. Dependencies are explicit and reusable across recordings.
        """

        self.config = config or PipelineConfig()
        if self.config.followup.enabled and on_sample is None:
            raise ValueError("Follow-up mode requires an on_sample feedback handler; use --followup")
        self.on_sample = on_sample
        if self.config.manual_timestamp_ns is not None and trigger_groups is not None:
            raise ValueError("Manual timestamp cannot be combined with custom trigger groups")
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
        self._manual_start_ns = (
            ManualTimestampConfig(cfg.manual_timestamp_ns, cfg.observation_duration_s).start_ns
            if cfg.manual_timestamp_ns is not None else None
        )
        self._next_tick = self._manual_start_ns
        self._last_time = None
        self.message_count = 0
        self.followup = None
        self.rolling = RollingObservation(cfg.observation_duration_s)
        self._manual_emitted = False
        self._last_sample_time = None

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
        # Manual mode needs one batch beyond the cutoff to establish coverage.
        timeframe = TimeFrame() if self.config.manual_timestamp_ns is not None else self.config.timeframe
        with closing(reader.iter_messages(topics, timeframe)) as messages:
            yield from self.iter_from_messages(source, messages)

    def iter_from_messages(
        self, source: SceneSource, messages: Iterator[BagMessage]
    ) -> Iterator[LLMSample]:
        """Run the same engine on a supplied chronological stream.

        Args: source supplies sample provenance; messages are decoded envelopes.
        Yields: Samples. Pre-start messages warm context; post-end messages are excluded.
            Manual mode emits once at the exact cutoff; optional follow-up
            continues from that cutoff until a terminal recommendation or EOF.
        Raises: ValueError if a manual cutoff is outside the selected message stream.
        """

        self._reset()
        self.run_metadata.setdefault(
            "trigger_groups", [describe_rule(group) for group in self.groups]
        )

        manual_time = self.config.manual_timestamp_ns
        end_reason = "recording_end"
        for timestamp, batch in groupby(messages, key=message_time):
            if self._last_time is not None and timestamp < self._last_time:
                raise ValueError("Message stream is not ordered by receipt time")
            if manual_time is not None and self._last_time is None and timestamp > manual_time:
                raise ValueError(f"Manual timestamp {manual_time} is before recording start {timestamp}")

            if (
                (manual_time is None or self.config.followup.enabled)
                and self.config.timeframe.end_ns is not None
                and timestamp >= self.config.timeframe.end_ns
            ):
                yield from self._advance_timers(source, self.config.timeframe.end_ns)
                end_reason = "timeframe_end"
                break

            # A later batch establishes coverage, but must never affect the cutoff.
            timer_limit = min(timestamp, manual_time + 1) if manual_time is not None and not self.config.followup.enabled else timestamp
            yield from self._advance_timers(source, timer_limit)
            if (manual_time is not None and timestamp > manual_time
                    and (not self.config.followup.enabled or (self._manual_emitted and self.followup is None))):
                return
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
            if timestamp == manual_time and not self.config.followup.enabled:
                return

        if self._last_time is not None:
            for event in self.episodes.finish(self._last_time):
                self._record_event(event)
                self.windows.discard(event.key)
        self.close_followup(end_reason, self._last_time)
        if manual_time is not None and not self._manual_emitted:
            raise ValueError(
                f"Manual timestamp {manual_time} is after recording end "
                f"{self._last_time} or no selected messages are available"
            )

    def _inside_window(self, timestamp: int) -> bool:
        """Check lower time bound.

        Args: timestamp is receipt time.
        Returns: Whether trigger evaluation is enabled.
        """

        start = self._manual_start_ns if self._manual_start_ns is not None else self.config.timeframe.start_ns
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
            if self.config.followup.enabled:
                self.rolling.append(item)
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
        while True:
            deadlines = [x for x in (self._next_tick, self.episodes.next_deadline_ns,
                         self.followup.next_ns if self.followup else None) if x is not None]
            timestamp = min(deadlines)
            if timestamp >= before_ns:
                return
            if self._inside_window(timestamp):
                yield from self._evaluate(source, timestamp)
            if timestamp == self._next_tick:
                self._next_tick += int(self.config.tick_s * 1e9)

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
                if self.followup is not None or (self.config.followup.enabled and self._last_sample_time == timestamp):
                    self.windows.discard(event.key)
                    self.events.append(dict(kind="followup_trigger_suppressed", timestamp_ns=str(timestamp), trigger_key=event.key))
                    continue
                self._manual_emitted = self._manual_emitted or self.config.manual_timestamp_ns is not None
                window = self.windows.finish(event, state)
                analysis = self.analyzer.analyze(window, self.history)
                sample = self.builder.build(
                    source, window, analysis, self.camera, self.run_metadata
                )
                if sample is not None:
                    if self.config.followup.enabled:
                        self.followup = FollowupSequence(sample, event, self.config.followup)
                        sample = self._feedback(sample, timestamp)
                    yield sample

                else:
                    skipped = event_record(event)
                    skipped.update(
                        kind="sample_skipped", outcome="failed",
                        reason="missing_fresh_camera",
                    )
                    self.events.append(skipped)

        if self.followup is not None and self.followup.next_ns == timestamp:
            original = self.followup.event
            event = replace(original, kind="followup", start_ns=timestamp - int(self.config.observation_duration_s * 1e9), timestamp_ns=timestamp)
            window = self.rolling.window(event, state)
            analysis = self.analyzer.analyze(window, self.history)
            sample = self.builder.build(source, window, analysis, self.camera, self.run_metadata)
            if sample is None:
                self._followup_event("followup_sample_skipped", timestamp, reason="missing_fresh_camera")
                self.followup.advance()
            else:
                yield self._feedback(sample, timestamp)

    def close_followup(self, reason, timestamp=None):
        """Finish an outstanding sequence as unresolved on EOF or orchestration error."""
        if self.followup is not None:
            time = timestamp if timestamp is not None else self._last_sample_time
            self._followup_event("followup_unresolved", time, reason=reason)
            self.followup = None

    def _followup_event(self, kind, timestamp, **details):
        """Append recording-time sequence diagnostics to the existing audit log."""
        self.events.append(dict(kind=kind, timestamp_ns=str(timestamp),
                                **self.followup.metadata(), **details))

    def _feedback(self, sample, timestamp):
        """Expose provenance, persist/infer through the injected handler, then schedule."""
        sequence = self.followup
        self._last_sample_time = timestamp
        metadata = dict(sequence.metadata(), decision_time_ns=str(timestamp))
        sample = replace(sample, manifest=dict(sample.manifest, followup=metadata))
        feedback = self.on_sample(sample)
        # A standalone callback may return one action. The baseline coordinator
        # returns one independently validated action per still-active variant.
        actions = feedback if isinstance(feedback, dict) else {'default': feedback}
        if not actions or any(not isinstance(key, str) or not key for key in actions):
            raise ValueError('Feedback must identify at least one evaluation branch')
        if sequence.pending_branches is None:
            sequence.pending_branches = set(actions)
        elif set(actions) - sequence.pending_branches:
            raise ValueError('Feedback cannot reopen a closed branch')
        known = (*sequence.config.continue_actions, *sequence.config.stop_actions)
        decisions = {}
        for branch in tuple(sorted(sequence.pending_branches)):
            action = actions.get(branch)
            valid = isinstance(action, str) and action in known
            decisions[branch] = action if valid else None
            self._followup_event("followup_decision", timestamp, branch_id=branch,
                                 sample_id=sample.sample_id, recommendation=action if valid else None,
                                 response_valid=valid)
            if valid and action in sequence.config.stop_actions:
                sequence.pending_branches.remove(branch)
                self._followup_event("followup_branch_closed", timestamp,
                                     branch_id=branch, recommendation=action)
        if not sequence.pending_branches:
            self._followup_event("followup_closed", timestamp, reason="terminal_recommendations",
                                 recommendations=decisions)
            self.followup = None
        else:
            sequence.advance(sample.sample_id)
        return sample

    def _record_event(self, event) -> None:
        """Append audit evidence.

        Args: event is a lifecycle transition.
        Returns: None.
        """

        self.events.append(event_record(event))


def message_time(message: BagMessage) -> int:
    """Read the grouping key. Args: message is an envelope. Returns: Receipt ns."""

    return message.received_ns
