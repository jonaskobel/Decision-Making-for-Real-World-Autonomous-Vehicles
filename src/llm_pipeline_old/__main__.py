"""Command-line entry point; prepare never imports or loads model weights."""

import argparse
from dataclasses import replace
import json
from pathlib import Path

from .config import load_config
from .pipeline import LLMPipeline, validate_saved_run, new_run_id
from .review import ReviewExporter
from .sample_loader import discover_samples


def main(argv: list[str] | None = None) -> int:
    """Run the requested experiment stage.

    Args: argv optionally supplies prepare, run, validate or review arguments.
    Returns: Exit status; model failures return 1, successful commands return 0.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run"):
        command = commands.add_parser(name)
        command.add_argument("--config", type=Path, required=True)
        command.add_argument("--samples", nargs="+", required=True)
        command.add_argument("--run-id")
        command.add_argument("--models", nargs="+", help="Select configured model IDs")
        command.add_argument("--limit", type=int, help="Use the first N discovered samples")
    validation = commands.add_parser("validate")
    validation.add_argument("run", type=Path)
    validation.add_argument("--ground-truth", type=Path)
    review = commands.add_parser("review")
    review.add_argument("directory", type=Path)
    review.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "validate":
        print(validate_saved_run(args.run, args.ground_truth))
        return 0
    if args.command == "review":
        output = args.output or args.directory / f"review_{new_run_id()}.md"
        print(ReviewExporter().export(args.directory, output))
        return 0
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    config = load_config(args.config)
    if args.models:
        selected = set(args.models)
        unknown = selected - {model.id for model in config.models}
        if unknown:
            parser.error(f"Models not configured: {', '.join(sorted(unknown))}")
        config = replace(config, models=tuple(model for model in config.models if model.id in selected))
    pipeline = LLMPipeline(config)
    samples = discover_samples(args.samples)
    if args.limit:
        samples = samples[:args.limit]
    failures = 0
    for path in pipeline.run(
        samples,
        run_models=args.command == "run", run_id=args.run_id,
    ):
        print(path)
        completion = json.loads((path / "completed.json").read_text())
        failures += completion["status"] == "finished_with_errors"
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
