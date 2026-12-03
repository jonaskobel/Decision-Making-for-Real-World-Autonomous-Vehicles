"""Repeat all periodic text-only samples five times with Qwen and Gemma.

From the project directory:
    python runs/run_002_text_only.py

Uses run_001's scene/model/repetition/sample workflow and weight lifecycle.
Only scene data is sent to the models; camera files are never attached.
Outputs are saved under each selected sample's llm_runs directory.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
for import_root in (PROJECT_ROOT, PROJECT_ROOT / "src"):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from llm_pipeline.config import load_config
from llm_pipeline.sample_loader import discover_samples
from runs.run_001 import resolve_config, run_samples

DEFAULT_SAMPLES = PROJECT_ROOT / "samples" / "samples_profile_periodic_text_only"
DEFAULT_CONFIG = (
    PROJECT_ROOT / "experiments/configs/readable_actions_single_line_text_only_v1.yaml"
)
LOGGER = logging.getLogger("text_only_scene_runs")


def main(argv: list[str] | None = None) -> tuple[Path, ...]:
    """Run selected samples with text-only variants and no automatic cleanup.

    Args: argv optionally supplies CLI arguments; defaults select all periodic
        text-only samples, both models, and five repetitions per sample/model.
    Returns: New repetition roots. Image-enabled configs fail before any writes
        or model loading; the shared runner always unloads each model session.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sample",
        "--samples",
        dest="samples",
        nargs="+",
        type=Path,
        default=[DEFAULT_SAMPLES],
    )
    parser.add_argument("--config", "--models", default=str(DEFAULT_CONFIG))
    parser.add_argument("--n-runs", type=int, default=5)
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)
    if args.n_runs < 1:
        parser.error("--n-runs must be positive")

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    config = load_config(resolve_config(args.config))
    if any(variant.include_image for variant in config.variants):
        parser.error("Text-only runs require include_image: false for every variant")

    outputs = run_samples(
        discover_samples(args.samples),
        config,
        n_runs=args.n_runs,
        run_id=args.run_id,
    )
    for root in outputs:
        print(root)
    return outputs


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        LOGGER.warning("Text-only run interrupted")
        raise SystemExit(130)
    except Exception:
        LOGGER.exception("Text-only run failed")
        raise SystemExit(1)
