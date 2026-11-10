"""Explicit logical groups and default hyperparameter wiring.

Add a group here (or pass groups to ScenePipeline). Leaf rules import interfaces,
never this module, avoiding circular imports.
"""

from dataclasses import dataclass

from ..config import PipelineConfig, ManualTimestampConfig
from ..interfaces import Trigger
from ..types import EvaluationContext, TriggerResult
from .stopped_vehicle import StoppedVehicleAheadTrigger
from .vehicle_queue import VehicleQueueTrigger
from .manual_timestamp import ManualTimestampTrigger


@dataclass(frozen=True)
class TriggerGroup:
    """Logical rule group.

    Args: name identifies the episode family; operator is all/any; triggers
        are leaves or groups; require_same_anchor binds AND witnesses.
    """

    name: str
    operator: str
    triggers: tuple[Trigger, ...]
    require_same_anchor: bool = True

    def __post_init__(self) -> None:
        """Check group definition. Returns: None; invalid groups raise ValueError."""
        if self.operator not in ("all", "any") or not self.triggers:
            raise ValueError("A group needs all/any and at least one rule")
        names = [t.name for t in self.triggers]
        if len(names) != len(set(names)):
            raise ValueError("Rule names within a group must be unique")

    @property
    def requires(self) -> tuple[str, ...]:
        """Return the union of required channels."""
        return tuple(
            dict.fromkeys(
                channel for rule in self.triggers for channel in rule.requires
            )
        )

    def evaluate(self, context: EvaluationContext) -> TriggerResult:
        """Combine three-valued results.

        Args: context is shared by all children.
        Returns: Group evidence; AND requires common anchors unless disabled.
        """
        results = tuple(rule.evaluate(context) for rule in self.triggers)
        statuses = [r.status for r in results]
        evidence = {
            r.name: {"status": r.status, "anchors": r.anchors, **r.evidence}
            for r in results
        }
        if self.operator == "any":
            true_results = [r for r in results if r.status == "true"]
            anchors = sorted({anchor for r in true_results for anchor in r.anchors})
            status = (
                "true"
                if true_results
                else ("unknown" if "unknown" in statuses else "false")
            )
            return TriggerResult(self.name, status, tuple(anchors), evidence)
        if "false" in statuses:
            return TriggerResult(self.name, "false", evidence=evidence)
        if "unknown" in statuses:
            return TriggerResult(self.name, "unknown", evidence=evidence)
        sets = [set(r.anchors) for r in results if r.anchors]
        anchors = (
            set.intersection(*sets)
            if sets and self.require_same_anchor
            else set().union(*sets)
        )
        if sets and not anchors:
            return TriggerResult(self.name, "false", evidence=evidence)
        return TriggerResult(self.name, "true", tuple(sorted(anchors)), evidence)


def build_trigger_groups(config: PipelineConfig) -> tuple[TriggerGroup, ...]:
    """Initialize the default rule chain with explicit hyperparameters.

    Args: config selects a manual timestamp or stopped and optional queue settings.
    Returns: Top-level OR alternatives; each group owns independent episodes.
    """
    if config.manual_timestamp_ns is not None:
        manual = ManualTimestampTrigger(ManualTimestampConfig(
            config.manual_timestamp_ns, config.observation_duration_s,
        ))
        return (TriggerGroup("manual_timestamp", "all", (manual,)),)
    stopped = StoppedVehicleAheadTrigger(config.stopped)
    if config.queue.enabled:
        queue = VehicleQueueTrigger(config.queue)
        return (TriggerGroup("stopped_vehicle_with_queue", "all", (stopped, queue)),)
    return (TriggerGroup("stopped_vehicle", "all", (stopped,)),)
