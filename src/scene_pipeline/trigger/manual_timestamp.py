"""A scene-level time trigger using the existing episode confirmation path."""

from ..config import ManualTimestampConfig
from ..types import EvaluationContext, TriggerResult


class ManualTimestampTrigger:
    """Observe the requested window independently of vehicle conditions.

    Args: config identifies the exact cutoff and preceding observation duration.
    """

    name = "manual_timestamp"
    requires = ()

    def __init__(self, config: ManualTimestampConfig):
        """Store timing. Args: config is manual timing. Returns: None."""
        self.config = config

    def evaluate(self, context: EvaluationContext) -> TriggerResult:
        """Activate the manual window; EpisodeManager confirms at its end.

        Args: context supplies the current causal replay time.
        Returns: An unanchored scene trigger with the requested cutoff as evidence.
        """
        active = self.config.start_ns <= context.state.timestamp_ns <= self.config.timestamp_ns
        return TriggerResult(
            self.name, "true" if active else "false",
            evidence={"requested_timestamp_ns": str(self.config.timestamp_ns)},
        )
