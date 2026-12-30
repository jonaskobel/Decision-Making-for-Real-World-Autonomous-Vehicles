"""Small structural interfaces; concrete modules need no inheritance."""

from typing import Protocol

from .types import (
    BagMessage,
    ChannelUpdate,
    EvaluationContext,
    TriggerResult,
    SceneState,
)


class Extractor(Protocol):
    """ROS projection contract.

    Attributes: topics are consumed ROS names; provides are produced channels.
    """

    topics: tuple[str, ...]
    provides: tuple[str, ...]

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Project one message.

        Args: message is a decoded envelope.
        Returns: Zero or more registered channel updates.
        """
        ...


class Trigger(Protocol):
    """Rule contract. Attributes: name identifies the rule; requires lists channels."""

    name: str
    requires: tuple[str, ...]

    def evaluate(self, context: EvaluationContext) -> TriggerResult:
        """Evaluate a rule.

        Args: context supplies shared state, history and geometry.
        Returns: Three-valued evidence with stable anchor IDs.
        """
        ...


class MapProvider(Protocol):
    """Optional map integration. Implementations must document their evidence."""

    def context(self, state: SceneState) -> dict:
        """Read map facts.

        Args: state is the causal decision snapshot.
        Returns: route/left_lane/intersection facts, with null for unknown.
        """
        ...
