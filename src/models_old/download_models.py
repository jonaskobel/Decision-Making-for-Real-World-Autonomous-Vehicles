"""Plan or explicitly download the CUDA study checkpoints, without loading them.

Default is a local dry run. --execute is required before any Hub access. Sources
are pinned in cuda_catalog; inference quantization happens later in GPU memory.
"""

import argparse
import json
from pathlib import Path
import sys

from .cuda_catalog import CUDA_MODELS
from .cuda_vlm import DOWNLOAD_EXCLUSIONS, DOWNLOAD_PATTERNS

DEFAULT_CONFIG = (
    Path(__file__).resolve().parents[2] / "experiments/configs/baseline_rtx5080.yaml"
)


def download_plan(
    config_path=None, model_ids=None, *, all_models=False, cache_dir=None
) -> list[dict]:
    """Resolve IDs/revisions locally; this function must never contact the Hub."""
    from llm_pipeline_old.config import ModelConfig, load_config

    if all_models:
        models = [ModelConfig(id=name) for name in CUDA_MODELS]
    elif model_ids:
        models = [ModelConfig(id=name) for name in model_ids]
    else:
        models = load_config(config_path or DEFAULT_CONFIG).models
    plan = []
    seen = set()
    for model in models:
        if model.id not in CUDA_MODELS:
            raise ValueError(f"Not a CUDA study model: {model.id}")
        spec = CUDA_MODELS[model.id]
        checkpoint = model.checkpoint or spec.checkpoint
        if checkpoint != spec.checkpoint and not model.revision:
            raise ValueError("A checkpoint override requires its own revision")
        revision = model.revision or spec.revision
        key = (checkpoint, revision)
        if key in seen:
            continue
        seen.add(key)
        plan.append(
            {
                "id": model.id,
                "checkpoint": checkpoint,
                "revision": revision,
                "cache_dir": cache_dir or model.cache_dir,
                "source_gb": spec.source_gb if checkpoint == spec.checkpoint else None,
                "quantization_at_load": model.quantization or spec.quantization,
                "gated": spec.family == "minicpm_v26",
                "custom_code": spec.trust_remote_code,
                "optional": spec.optional,
            }
        )
    return plan


def execute_plan(plan: list[dict], *, max_workers: int = 1) -> list[dict]:
    """Download each snapshot and return ordered success/failure records.

    A failed checkpoint does not stop later downloads. User interrupts propagate;
    this function never imports Torch, instantiates models or runs inference.
    """
    if type(max_workers) is not int or max_workers < 1:
        raise ValueError("max_workers must be positive")
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import GatedRepoError

    results = []
    for entry in plan:
        print(f"Downloading {entry['checkpoint']}@{entry['revision']}", flush=True)
        try:
            path = snapshot_download(
                entry["checkpoint"],
                revision=entry["revision"],
                cache_dir=entry["cache_dir"],
                allow_patterns=list(DOWNLOAD_PATTERNS),
                ignore_patterns=list(DOWNLOAD_EXCLUSIONS),
                max_workers=max_workers,
            )
        except Exception as error:
            failed = dict(
                entry, status="failed", error=f"{type(error).__name__}: {error}"
            )
            if isinstance(error, GatedRepoError):
                failed["access_url"] = f"https://huggingface.co/{entry['checkpoint']}"
            results.append(failed)
            print(
                f"Failed: {entry['checkpoint']}: {failed['error']}",
                file=sys.stderr,
                flush=True,
            )
            if "access_url" in failed:
                print(
                    f"Request model access at {failed['access_url']}; continuing with remaining models.",
                    file=sys.stderr,
                    flush=True,
                )
            continue
        results.append(dict(entry, status="downloaded", snapshot=str(path)))
        print(f"Ready: {path}", flush=True)
    return results


def main(argv=None) -> int:
    """Print a dry-run manifest or execute explicitly requested downloads."""
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--config", type=Path, help="Experiment YAML; defaults to baseline_rtx5080.yaml"
    )
    selection.add_argument("--models", nargs="+", help="Stable CUDA model IDs")
    selection.add_argument(
        "--all",
        action="store_true",
        help="All 16 catalog entries, including optional models",
    )
    parser.add_argument(
        "--cache-dir",
        help="Hugging Face Hub cache directory; also set this for inference",
    )
    parser.add_argument("--max-workers", type=int, default=1)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually download; default is offline dry run",
    )
    args = parser.parse_args(argv)
    if args.max_workers < 1:
        parser.error("--max-workers must be positive")
    plan = download_plan(
        args.config, args.models, all_models=args.all, cache_dir=args.cache_dir
    )
    print(
        json.dumps(
            {
                "mode": "download" if args.execute else "dry_run",
                "source_gb_estimate": round(sum(e["source_gb"] or 0 for e in plan), 2),
                "models": plan,
            },
            indent=2,
        )
    )
    if args.execute:
        results = execute_plan(plan, max_workers=args.max_workers)
        completed = [entry for entry in results if entry["status"] == "downloaded"]
        failed = [entry for entry in results if entry["status"] == "failed"]
        print(
            json.dumps(
                {
                    "mode": "download_summary",
                    "completed_count": len(completed),
                    "failed_count": len(failed),
                    "models": results,
                },
                indent=2,
            )
        )
        return 1 if failed else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
