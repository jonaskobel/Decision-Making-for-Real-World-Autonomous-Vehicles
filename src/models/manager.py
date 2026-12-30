"""Select an unloaded model from the two catalogs."""

from .gguf.catalog import MODELS as GGUF_MODELS
from .gguf.session import GGUFSession
from .transformers.catalog import MODELS as TRANSFORMERS_MODELS
from .transformers.session import TransformersSession


def list_models() -> list[str]:
    """Return all registered model IDs."""

    return list(TRANSFORMERS_MODELS) + list(GGUF_MODELS)


def create_model(model_id: str) -> TransformersSession | GGUFSession:
    """Create an unloaded model for a registered ID."""

    if model_id in TRANSFORMERS_MODELS:
        return TransformersSession(TRANSFORMERS_MODELS[model_id])

    if model_id in GGUF_MODELS:
        return GGUFSession(GGUF_MODELS[model_id])

    raise ValueError(f"Unknown model: {model_id}")
