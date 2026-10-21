"""Command-line entry point; prepare never imports or loads model weights."""

import argparse
from pathlib import Path

from .config import load_config
from .pipeline import LLMPipeline, validate_saved_run, new_run_id
from .review import ReviewExporter
from .sample_loader import discover_samples


def main() -> None:
    """Run the requested experiment stage.

    Args: Command-line arguments select prepare, run, validate or review.
    Returns: None; created artifact paths are printed.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run"):
        command = commands.add_parser(name)
        command.add_argument("--config", type=Path, required=True)
        command.add_argument("--samples", nargs="+", required=True)
        command.add_argument("--run-id")
    validation = commands.add_parser("validate")
    validation.add_argument("run", type=Path)
    validation.add_argument("--ground-truth", type=Path)
    review = commands.add_parser("review")
    review.add_argument("directory", type=Path)
    review.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "validate":
        print(validate_saved_run(args.run, args.ground_truth))
        return
    if args.command == "review":
        output = args.output or args.directory / f"review_{new_run_id()}.md"
        print(ReviewExporter().export(args.directory, output))
        return
    pipeline = LLMPipeline(load_config(args.config))
    for path in pipeline.run(
        discover_samples(args.samples),
        run_models=args.command == "run", run_id=args.run_id,
    ):
        print(path)


if __name__ == "__main__":
    main()
