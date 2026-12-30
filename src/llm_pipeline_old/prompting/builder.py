"""Invoke a selected Python template and attach explicit image provenance."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import inspect
from pathlib import Path

from ..config import VariantConfig
from ..types import LoadedSample, PreparedPrompt, Template
from .formatting import json_text, response_schema
from .loaders import ActionSetLoader, SystemPromptLoader
from .manager import TemplateManager


def digest(data: bytes) -> str:
    """Hash exact bytes. Args: data is the complete payload. Returns: SHA-256 hex."""
    return hashlib.sha256(data).hexdigest()


def template_sources(template: Template) -> dict[str, str]:
    """Snapshot built-in formatting dependencies and the selected template source.

    Args: template identifies a registered Python function.
    Returns: Source text by relative module name, including an external template.
    """

    root = Path(__file__).parent
    sources = {
        str(path.relative_to(root)): path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*.py"))
    }
    path = inspect.getsourcefile(template.render)
    if path is None:
        raise ValueError("A registered template must have inspectable Python source")
    sources["selected_template.py"] = Path(path).read_text(encoding="utf-8")
    return sources


class PromptBuilder:
    """Build prepared requests. Args: resources is explicit; manager selects templates."""

    def __init__(self, resources: Path, manager: TemplateManager | None = None):
        """Create lightweight loaders. Args: resources and optional registry. Returns: None."""
        self.manager = manager or TemplateManager()
        self.systems = SystemPromptLoader(resources / "system_prompts")
        self.actions = ActionSetLoader(resources / "actions")

    def build(self, sample: LoadedSample, variant: VariantConfig) -> PreparedPrompt:
        """Render one variant without model calls or output writes.

        Args: sample supplies relevant facts and image; variant selects resources.
        Returns: Complete model input with source snapshots and content hashes.
        Raises: ValueError for incompatible resources, unavailable images,
            mutated inputs or empty prompts.
        """

        template = self.manager.select(variant.template)
        actions = self.actions.load(variant.action_set)
        compatibility = actions.document.get("compatibility", {})
        required_system = compatibility.get("system_prompt")
        if required_system and variant.system_prompt != required_system:
            raise ValueError(
                f"Action set {actions.reference} requires "
                f"system_prompt={required_system}, got {variant.system_prompt}"
            )
        allowed_templates = compatibility.get("templates")
        if allowed_templates and variant.template not in allowed_templates:
            raise ValueError(
                f"Action set {actions.reference} requires one of these templates: "
                f"{', '.join(allowed_templates)}; got {variant.template}"
            )
        system = self.systems.load(variant.system_prompt)
        image = sample.image if variant.include_image else None
        if variant.include_image and image is None:
            raise ValueError(
                f"{sample.sample_id}: variant {variant.id} requires an image"
            )
        data = deepcopy(sample.data)
        if not template.include_extensions:
            data = replace(data, extensions={})
        data = replace(
            data, camera=dict(data.camera, attached_to_prompt=image is not None)
        )
        before = json_text(data.to_dict())
        render_actions = deepcopy(actions)
        text = template.render(data, render_actions, system)
        if json_text(data.to_dict()) != before:
            raise ValueError(f"Template mutated SampleData: {template.reference}")

        if render_actions.document != actions.document:
            raise ValueError(f"Template mutated ActionSet: {template.reference}")

        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Template returned no text: {template.reference}")

        sources = template_sources(template)
        provenance = {
            "template": template.reference,
            "system_prompt": system.reference,
            "system_text": system.text,
            "action_set": actions.reference,
            "action_document": actions.document,
            "template_sources": sources,
            "template_sources_sha256": digest(json_text(sources).encode()),
            "system_sha256": digest(system.text.encode()),
            "actions_sha256": digest(json_text(actions.document).encode()),
            "sample_data_sha256": digest(before.encode()),
            "prompt_sha256": digest(text.encode()),
            "image_sha256": None if image is None else digest(image.read_bytes()),
            "include_image": variant.include_image,
        }
        return PreparedPrompt(
            sample.sample_id,
            variant.id,
            text,
            image,
            response_schema(actions, data.object_ids),
            provenance,
        )
