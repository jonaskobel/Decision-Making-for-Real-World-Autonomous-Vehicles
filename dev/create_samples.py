"""Export the first confirmed sample from every scene, without prompts or models.

Run from any directory:
    python dev/create_samples.py
    python dev/create_samples.py --config src/scene_pipeline/params/profile_03.yml
    python dev/create_samples.py --no-plots

Default output: samples/all_scenes/<UTC run ID>/<scene alias>/sample_<hash>/.
Scenes without a confirmed sample are reported; no artificial sample is created.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import traceback
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import yaml

from scenes.__main__ import main as run_pipeline


def main(argv=None) -> int:
    """Export at most one sample per alias; return 1 for missing/failed samples.

    Args: argv is an optional CLI argument list.
    Returns: Exit status; results.json records each scene's outcome and path.
    Scene failures are reported individually so remaining scenes are attempted.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenes", type=Path, default=PROJECT_ROOT / "scenes/scenes.yml"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / "src/scene_pipeline/params/profile_02.yml",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "samples/all_scenes",
        help="Parent directory; each invocation creates a new run directory.",
    )
    parser.add_argument(
        "--no-plots", action="store_true", help="Skip all plot HTML files."
    )
    args = parser.parse_args(argv)
    scenes_file = args.scenes.expanduser().resolve()
    config_file = args.config.expanduser().resolve()
    if not config_file.is_file():
        raise FileNotFoundError(config_file)
    records = yaml.safe_load(scenes_file.read_text(encoding="utf-8"))["scenes"]
    aliases = [item["alias"] for item in records]
    if not aliases or len(set(aliases)) != len(aliases):
        raise ValueError("scenes.yml must contain nonempty, unique aliases")
    for alias in aliases:
        if (
            not isinstance(alias, str)
            or alias in ("", ".", "..")
            or Path(alias).name != alias
        ):
            raise ValueError(f"Scene alias must be a directory basename: {alias!r}")

    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ") + "_" + uuid4().hex[:8]
    )
    output = args.output.expanduser().resolve() / run_id
    output.mkdir(parents=True, exist_ok=False)
    results = []
    print(
        f"Exporting up to one sample for each of {len(aliases)} scenes: {output}",
        flush=True,
    )
    for index, alias in enumerate(aliases, 1):
        target = output / alias
        print(f"\n[{index}/{len(aliases)}] {alias}", flush=True)
        result = {"scene": alias, "directory": str(target)}
        command = [
            "--scene",
            alias,
            "--scenes",
            str(scenes_file),
            "--config",
            str(config_file),
            "--output",
            str(target),
            "--max-samples",
            "1",
        ]
        if args.no_plots:
            command.append("--no-plots")
        try:
            run_pipeline(command)
            manifests = sorted(target.glob("sample_*/manifest.json"))
            result["status"] = "created" if manifests else "no_sample"
            if manifests:
                result["sample_directory"] = str(manifests[0].parent)
            else:
                print(f"No confirmed sample for {alias}.", flush=True)
        except Exception as error:
            result.update(status="error", error=f"{type(error).__name__}: {error}")
            traceback.print_exc()
        results.append(result)
        (output / "results.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    created = sum(item["status"] == "created" for item in results)
    print(
        f"\nCreated {created}/{len(aliases)} samples. Results: {output / 'results.json'}",
        flush=True,
    )
    return int(created != len(aliases))


if __name__ == "__main__":
    raise SystemExit(main())
