"""Run one prompt against one or both local models."""

import argparse
from pathlib import Path

from . import manager
from .pipeline import run_models
from .types import GenerationConfig, ModelRequest


def main() -> None:
    """Parse one request and print each model's answer and inference time."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", choices=manager.list_models())
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--system-prompt")
    parser.add_argument("--image", type=Path)
    args = parser.parse_args()

    if args.image is not None and not args.image.is_file():
        parser.error(f"Image not found: {args.image}")

    request = ModelRequest(args.prompt, args.system_prompt, args.image)
    try:
        results = run_models(args.models, [request], GenerationConfig())
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    for result in results:
        print(f"{result.model_id} ({result.inference_time_s:.3f} s)")
        print(result.text)


if __name__ == "__main__":
    main()
