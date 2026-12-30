"""Run requests sequentially with one loaded model at a time."""

from collections.abc import Sequence

from . import manager
from .types import GenerationConfig, ModelRequest, ModelResult


def run_models(
    model_ids: Sequence[str],
    requests: Sequence[ModelRequest],
    config: GenerationConfig,
) -> list[ModelResult]:
    """Return results in model and request order, releasing each model on exit."""

    results = []
    for model_id in model_ids:
        model = manager.create_model(model_id)
        try:
            model.load()

            for request in requests:
                result = model.generate(request, config)
                results.append(result)
        finally:
            model.unload()

    return results
