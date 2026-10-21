"""Template A: complete relevant scene facts as JSON."""

from scene_pipeline.types import SampleData
from ...types import ActionSet, SystemPrompt
from ..formatting import json_text, output_instructions


def build_prompt(
    sample: SampleData, actions: ActionSet, system_prompt: SystemPrompt
) -> str:
    """Compose the full-JSON variant.

    Args: sample contains relevant facts; actions defines decisions; system_prompt
        supplies the complete shared instructions.
    Returns: Complete prompt string; image delivery is described in sample.camera.
    """
    return "\n\n".join(
        (
            system_prompt.text,
            actions.document["text"],
            "Select the next semantic maneuver recommendation from the supplied evidence.",
            "SCENE OBSERVATIONS\n" + json_text(sample.to_dict()),
            output_instructions(actions, sample),
        )
    )
