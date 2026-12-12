"""Explicit template registry; selection never executes a template."""

from ..types import Template
from .templates import (
    full_json,
    compact_facts,
    maneuver_alternatives,
    staged_assessment,
    context_prompts,
    context_prompts_v2,
    readable_scene,
)


class TemplateManager:
    """Select registered formatters. Args: templates optionally replaces defaults."""

    def __init__(self, templates: tuple[Template, ...] | None = None):
        """Build the explicit registry. Args: templates supplies extensions. Returns: None."""
        entries = templates if templates is not None else default_templates()
        self.templates = {item.reference: item for item in entries}
        if len(entries) != len(self.templates):
            raise ValueError("Duplicate template references")

    def select(self, reference: str) -> Template:
        """Select without rendering. Args: reference is a registered ID. Returns: Template."""
        if reference not in self.templates:
            raise ValueError(f"Unknown template: {reference}")
        return self.templates[reference]


def default_templates() -> tuple[Template, ...]:
    """Declare built-in formatters. Args: None. Returns: Explicit versioned templates."""
    return (
        Template("full_json_v1", full_json.build_prompt),
        Template("compact_facts_v1", compact_facts.build_prompt),
        Template("readable_scene_v1", readable_scene.build_prompt),
        Template("readable_scene_single_line_v1", readable_scene.build_single_line_prompt),
        Template("maneuver_alternatives_v1", maneuver_alternatives.build_prompt),
        Template("staged_assessment_v1", staged_assessment.build_prompt),
        Template("maneuver_alternatives_v2", maneuver_alternatives.build_scene_prompt),
        Template("staged_assessment_v2", staged_assessment.build_scene_prompt),
        Template("maneuver_alternatives_v3", maneuver_alternatives.build_scene_prompt),
        Template("staged_assessment_v3", staged_assessment.build_justification_prompt),
        Template("compact_history_v1", context_prompts.compact_history, include_extensions=True),
        Template("compact_context_v1", context_prompts.compact_current, include_extensions=True),
        Template("structured_history_v1", context_prompts.structured_history, include_extensions=True),
        Template("compact_history_v2", context_prompts_v2.compact_history, include_extensions=True),
        Template("compact_context_v2", context_prompts_v2.compact_current, include_extensions=True),
        Template("structured_history_v2", context_prompts_v2.structured_history, include_extensions=True),
    )
