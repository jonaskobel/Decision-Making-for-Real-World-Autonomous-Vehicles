"""Template B: dynamic factual descriptions of ego, objects and traffic."""

from scene_pipeline.types import SampleData
from ...types import ActionSet, SystemPrompt
from ..formatting import (
    describe_fields,
    describe_objects,
    describe_context,
    output_instructions,
)


def describe_ego(sample: SampleData) -> str:
    """Describe motion and waiting separately.

    Args: sample supplies the observed ego state.
    Returns: Two sections without inferring the cause of waiting.
    """
    return "\n\n".join(
        (
            describe_fields("EGO", dict(sample.scene["ego"])),
            describe_fields("EGO WAITING", dict(sample.scene["ego_waiting"])),
        )
    )


def describe_scene(sample: SampleData) -> str:
    """Assemble compact facts shared by templates B and C.

    Args: sample contains relevant-only scene facts.
    Returns: Ordered factual sections retaining unknowns.
    """
    scene = sample.scene
    return "\n\n".join(
        (
            describe_ego(sample),
            describe_fields("ROUTE", dict(scene["route"])),
            describe_fields("LEFT LANE", dict(scene["left_lane"])),
            describe_objects(sample),
            describe_fields("TRAFFIC SIGNAL", dict(scene["traffic_signal"])),
            describe_fields("INTERSECTION", dict(scene["intersection"])),
            describe_context(sample),
        )
    )


def build_prompt(
    sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt
) -> str:
    """Compose the factual variant.

    Args: sample provides facts; actions provides decisions; system_prompt provides
        the unchanged versioned instructions.
    Returns: Complete prompt text.
    """
    return "\n\n".join(
        (
            system_prompt.text,
            actions.document["text"],
            "Select the next semantic maneuver recommendation from these facts.",
            describe_scene(sample),
            output_instructions(actions, sample),
        )
    )
