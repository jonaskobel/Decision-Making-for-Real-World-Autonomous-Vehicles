"""Template D: a single request with three assessment instructions."""

from scene_pipeline.types import SampleData
from ...types import ActionSet, SystemPrompt
from ..formatting import json_text, output_instructions


def build_prompt(
    sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt
) -> str:
    """Compose the staged variant without running intermediate model calls.

    Args: sample contains facts; actions defines decisions; system_prompt supplies
        the complete versioned instructions.
    Returns: One prompt requesting one structured answer.
    """
    stages = (
        "STAGE 1: SCENE INTERPRETATION\n"
        "Assess local obstruction versus traffic-related waiting from the supplied evidence.\n\n"
        "STAGE 2: MANEUVER COMPARISON\n"
        "Compare continuation, slowing/stopping, waiting, lane changes and passing. "
        "Distinguish a candidate recommendation from execution approval.\n\n"
        "STAGE 3: STRUCTURED RECOMMENDATION\n"
        "Select one recommendation and report supported evidence and outstanding checks. "
        "Do not output the stages or a reasoning transcript; return the shared schema."
    )
    return "\n\n".join(
        (
            system_prompt.text,
            actions.document["text"],
            stages,
            "SCENE OBSERVATIONS\n" + json_text(sample.to_dict()),
            output_instructions(actions, sample),
        )
    )


def build_scene_prompt(
    sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt
) -> str:
    """Assess scene, lanes and action before returning the compact contract.

    Args: sample supplies facts; actions defines codes; system_prompt supplies policy.
    Returns: One v2 request, with no intermediate answers or additional fields.
    """
    stages = (
        "STAGE 1: SCENE AND LANES\n"
        "Identify the road context, ego lane and immediately adjacent spaces. "
        "Pair established labels with evidence and unknown labels with hypotheses.\n\n"
        "STAGE 2: DECISIVE CONDITION AND ACTION\n"
        "Compare stopping, waiting, route continuation and bypass candidates "
        "using the action-set priority and observed ego motion.\n\n"
        "STAGE 3: CODED OUTPUT\n"
        "Return only the nine fields in the schema, with one code each. "
        "Do not output the stages or a reasoning transcript."
    )
    return "\n\n".join(
        (
            system_prompt.text,
            actions.document["text"],
            stages,
            "SCENE OBSERVATIONS\n" + json_text(sample.to_dict()),
            output_instructions(actions, sample),
        )
    )


def build_justification_prompt(
    sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt
) -> str:
    """Assess each lateral alternative before selecting a v3 planning candidate.

    Args: sample supplies facts; actions defines codes; system_prompt supplies policy.
    Returns: One eleven-code request with no intermediate answers or prose.
    """
    stages = (
        "STAGE 1: SCENE AND LANES\n"
        "Identify ego's lane and the immediately adjacent spaces. Pair established "
        "labels with evidence and unknown labels with hypotheses.\n\n"
        "STAGE 2: LEFT AND RIGHT ALTERNATIVES\n"
        "Assign justify_left and justify_right. Distinguish a candidate needing "
        "actor checks from an established conflict or other exclusion. Missing "
        "rear clearance alone is not a veto.\n\n"
        "STAGE 3: ACTION AND CODED OUTPUT\n"
        "Apply the action-set priority and topology rules: an adjacent same-direction "
        "lane uses LANE_CHANGE; another driveable side space uses PASSING. "
        "Return only the eleven schema fields with one code each, without stages "
        "or a reasoning transcript."
    )
    return "\n\n".join(
        (
            system_prompt.text,
            actions.document["text"],
            stages,
            "SCENE OBSERVATIONS\n" + json_text(sample.to_dict()),
            output_instructions(actions, sample),
        )
    )
