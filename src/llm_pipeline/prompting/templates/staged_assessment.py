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
