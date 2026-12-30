"""Run every request with one model before releasing that model."""

from collections.abc import Callable
from time import perf_counter

from ..config import ModelConfig
from ..types import ModelResult, ModelSession, PreparedPrompt
from .registry import default_models


def generate_one(session: ModelSession, prompt: PreparedPrompt) -> ModelResult:
    """Capture one answer, including partial text and explicit failures.

    Args: session owns a loaded model; prompt is one complete request.
    Returns: Result with raw chunks and measured generation duration.
    """
    started = perf_counter()
    chunks = []
    try:
        for chunk in session.generate(prompt):
            chunks.append(chunk)
    except Exception as error:
        return ModelResult(
            session.model_id,
            "error",
            "".join(chunks),
            perf_counter() - started,
            f"{type(error).__name__}: {error}",
            metadata=getattr(session, "metadata", {}),
        )
    return ModelResult(
        session.model_id, "ok", "".join(chunks), perf_counter() - started,
        metadata=getattr(session, "metadata", {}),
    )


class ModelRunner:
    """Sequential model lifecycle. Args: factories can add or replace model backends."""

    def __init__(self, factories: dict[str, Callable] | None = None):
        """Store explicit factories. Args: factories optionally replaces defaults. Returns: None."""
        self.factories = default_models() if factories is None else factories

    def run(
        self,
        config: ModelConfig,
        prompts: tuple[PreparedPrompt, ...],
        on_result: Callable[[PreparedPrompt, ModelResult], None],
    ) -> dict:
        """Load once, persist each result through a callback, and always unload.

        Args: config selects a model; prompts contains all samples/variants;
            on_result receives each completed or failed request immediately.
        Returns: Lifecycle timings and load diagnostics.
        Raises: Unknown model, output-write and unload failures remain explicit.
        """
        if config.id not in self.factories:
            raise ValueError(f"Unknown model: {config.id}")
        session = None
        started = perf_counter()
        load_error = None
        try:
            try:
                session = self.factories[config.id](config)
                session.load()
            except Exception as error:
                load_error = f"{type(error).__name__}: {error}"
            load_s = perf_counter() - started
            if load_error is not None:
                result = ModelResult(config.id, "error", "", 0.0, load_error,
                                     metadata=getattr(session, "metadata", {}))
                for prompt in prompts:
                    on_result(prompt, result)
                return {
                    "load_s": load_s,
                    "load_error": load_error,
                    "requests": len(prompts),
                    "failed_requests": len(prompts),
                }
            failures = 0
            for prompt in prompts:
                result = generate_one(session, prompt)
                failures += result.status == "error"
                on_result(prompt, result)
            return {
                "load_s": load_s,
                "load_error": None,
                "requests": len(prompts),
                "failed_requests": failures,
            }
        finally:
            if session is not None:
                session.unload()
