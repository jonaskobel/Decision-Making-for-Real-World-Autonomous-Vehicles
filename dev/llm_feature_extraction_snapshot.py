"""Additive continuation of llm_feature_extraction.py. Does not invoke an LLM."""

from pathlib import Path
import argparse
import json
import sys

# Works both with an editable install and direct execution from this checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data_pipeline.scene_loader import load_scene, DEFAULT_SCENES_PATH
from data_pipeline.snapshot_fusion import extract_llm_snapshot
from data_pipeline.fusion import FusionConfig


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="ROS snapshot -> all_objects + LLM JSON + final front RGB frame"
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--scene", help="Alias in scenes.yml")
    source.add_argument("--bag", nargs="+", type=Path, help="One or more MCAP paths")
    time = parser.add_mutually_exclusive_group(required=True)
    time.add_argument("--end", help="Window end as timezone-aware timestamp")
    time.add_argument(
        "--snapshot-s", type=float, help="Seconds after earliest bag record"
    )
    parser.add_argument("--duration-s", type=float, default=5.0)
    parser.add_argument(
        "--history-s",
        type=float,
        default=0.0,
        help="Additional history BEFORE the main window",
    )
    parser.add_argument("--scenes-config", type=Path, default=DEFAULT_SCENES_PATH)
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New output directory; must not already exist",
    )
    parser.add_argument("--max-age-s", type=float, default=0.3)
    parser.add_argument("--match-radius-m", type=float, default=2.0)
    parser.add_argument("--ambiguity-margin-m", type=float, default=0.75)
    parser.add_argument("--corridor-half-width-m", type=float, default=1.5)
    parser.add_argument("--stationary-speed-mps", type=float, default=0.3)
    parser.add_argument("--lookahead-m", type=float, default=40.0)
    parser.add_argument(
        "--max-objects",
        type=int,
        default=None,
        help="Optional relevant-object cap (default: all relevant)",
    )
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("--output already exists; choose a new directory")
    config = FusionConfig(
        max_age_s=args.max_age_s,
        match_radius_m=args.match_radius_m,
        ambiguity_margin_m=args.ambiguity_margin_m,
        corridor_half_width_m=args.corridor_half_width_m,
        stationary_speed_mps=args.stationary_speed_mps,
        lookahead_m=args.lookahead_m,
        max_objects=args.max_objects,
    )
    paths = (
        load_scene(args.scene, description=False, config_path=args.scenes_config).paths
        if args.scene
        else args.bag
    )
    run = extract_llm_snapshot(
        paths,
        output_dir=args.output,
        config=config,
        end_time=args.end,
        snapshot_s=args.snapshot_s,
        duration_s=args.duration_s,
        history_s=args.history_s,
    )
    print(
        json.dumps(
            {
                "all_objects": len(run.fusion.all_objects),
                "relevant_objects": len(run.fusion.llm_input["objects"]),
                "files": {k: str(v) for k, v in run.paths.items()},
            },
            indent=2,
        )
    )
    return run


if __name__ == "__main__":
    main()
