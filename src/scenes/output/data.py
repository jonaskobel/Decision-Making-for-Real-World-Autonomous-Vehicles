"""Prepare prompt facts without exposing full state or annotations."""

from copy import deepcopy

from ..types import SampleData
from .summary import validate_summary
from .context import validate_extensions


def build_sample_data(
    summary: dict, manifest: dict, extensions: dict | None = None
) -> SampleData:
    """Snapshot relevant scene facts, including exports from older runs.

    Args:
        summary: Scene schema 1.0, possibly containing unknown-relevance objects.
        manifest: Camera metadata and optional selection-quality counts.
        extensions: Optional additional observations, excluded from legacy scene.
    Returns:
        Independent SampleData; retained IDs are never renumbered.
    Raises:
        ValueError: The scene violates its schema or reference contract.
    """
    validate_summary(summary)
    if extensions is not None:
        validate_extensions(extensions)
    scene = deepcopy(summary)
    selected = [
        obj for obj in scene["objects"]
        if obj["relevance"]["status"] == "relevant"
    ]
    ids = {obj["id"] for obj in selected}
    excluded = len(scene["objects"]) - len(selected)
    scene["objects"] = selected
    waiting = scene["ego_waiting"]
    waiting["blocking_object_ids"] = [
        identity for identity in waiting["blocking_object_ids"] if identity in ids
    ]
    if waiting["blocking_object_id"] not in ids:
        waiting["blocking_object_id"] = None
    quality = deepcopy(manifest.get("selection_quality", {}))
    quality["selection_policy"] = "relevant_only"
    quality["excluded_uncertain_count"] = (
        quality.get("excluded_uncertain_count", 0) + excluded
    )
    validate_summary(scene)
    return SampleData(
        scene, deepcopy(manifest.get("camera", {})), quality,
        deepcopy(extensions) if extensions is not None else {},
    )
