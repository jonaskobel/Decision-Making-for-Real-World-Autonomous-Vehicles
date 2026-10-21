"""Template C: organize existing observations by maneuver alternative."""

from scene_pipeline.types import SampleData
from ...types import ActionSet, SystemPrompt
from ..formatting import describe_fields, value_text, output_instructions
from .compact_facts import describe_scene


def describe_current_corridor(sample: SampleData) -> str:
    """List corridor occupants without claiming causal blockage.

    Args: sample contains precomputed corridor-overlap evidence.
    Returns: Current-corridor observations.
    """
    occupants = [
        obj["id"] for obj in sample.objects if obj["blocks_ego_corridor"] is True
    ]
    return (
        "CURRENT CORRIDOR\n"
        f"Objects with reported corridor overlap: {value_text(occupants)}.\n"
        "Overlap does not establish stopping cause or an executable alternative."
    )


def describe_left_lane_context(sample: SampleData) -> str:
    """Group reported left-lane facts with actors observed to ego's left.

    Args: sample supplies relevant object positions and reported lane properties.
    Returns: Context without equating lateral position with lane membership.
    """
    lateral_ids = [
        obj["id"]
        for obj in sample.objects
        if obj["relative_position_m"]["left"] is not None
        and obj["relative_position_m"]["left"] > 0
    ]
    return (
        describe_fields(
            "LEFT LANE CHANGE: REPORTED FACTS", dict(sample.scene["left_lane"])
        )
        + f"\nRelevant actors at positive left coordinates: {value_text(lateral_ids)}. "
        "Lateral position alone does not establish lane membership or a conflict."
    )


def describe_alternatives(sample: SampleData) -> str:
    """Arrange reported facts into maneuver contexts.

    Args: sample supplies ego motion, waiting and lane facts.
    Returns: Descriptions, without selecting or approving a maneuver.
    """
    return "\n\n".join(
        (
            describe_current_corridor(sample),
            describe_fields(
                "CONTINUE / SLOW DOWN / STOP: EGO", dict(sample.scene["ego"])
            ),
            describe_fields("WAIT: OBSERVATIONS", dict(sample.scene["ego_waiting"])),
            describe_left_lane_context(sample),
            "RIGHT LANE CHANGE\nNo explicit right-lane assessment is supplied.",
            "PASSING OUTSIDE AN ADJACENT SAME-DIRECTION LANE\n"
            "No explicit opposing-lane or shoulder clearance and legality is supplied.",
        )
    )


def build_prompt(
    sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt
) -> str:
    """Compose the maneuver-oriented variant.

    Args: sample provides facts; actions defines the shared choices; system_prompt
        supplies the common instructions.
    Returns: Complete text with alternatives and all relevant factual records.
    """
    return "\n\n".join(
        (
            system_prompt.text,
            actions.document["text"],
            "Compare the maneuver alternatives using only the supplied evidence.",
            describe_alternatives(sample),
            "COMPLETE DECISION-RELEVANT FACTS\n" + describe_scene(sample),
            output_instructions(actions, sample),
        )
    )
