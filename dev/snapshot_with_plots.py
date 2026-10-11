"""Simple entry point: load a snapshot, save/show three plots, and print JSON.

Copy this file into dev/ or run it directly from its current location.
Existing project files are not modified.
"""

from datetime import datetime, timezone
from pathlib import Path
import json
import sys

import matplotlib.pyplot as plt
import numpy as np

# Discover the repository automatically; otherwise use the known project path.
PROJECT_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "src/data_pipeline").is_dir()),
    Path(
        "/Users/jonaskobel/Library/Mobile Documents/com~apple~CloudDocs/"
        "TUM /Semesterarbeit/Decision-Making-for-Real-World-Autonomous-Vehicles"
    ),
)
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from data_pipeline.scene_loader import load_scene
from data_pipeline.fusion import FusionConfig, latest
from data_pipeline.fusion_geometry import finite, path_xy, project, clip_path
from data_pipeline.snapshot_fusion import extract_llm_snapshot


def plot_objects(run, config):
    """Plot all current tracks in a shared world frame, colored by relevance."""
    window, fusion = run.window, run.fusion
    fig, ax = plt.subplots(figsize=(10, 7))
    ego = latest(window, "ego", config)
    quality = fusion.llm_input["data_quality"]
    coordinates = (
        [finite(ego.data.get("position_x")), finite(ego.data.get("position_y"))]
        if ego
        else [None, None]
    )
    if None not in coordinates and quality["ego_track_geometry_compatible"]:
        origin = np.array(coordinates)
        ax.scatter(0, 0, marker="^", s=120, color="black", label="Ego")
        ref = latest(window, "reference", config)
        if ref and quality["reference_path_usable"]:
            path = path_xy(ref.data.get("points", ()))
            if path is not None:
                ego_s, _ = project(origin, path)
                segment = clip_path(path, ego_s, ego_s + config.lookahead_m)
                if segment is not None:
                    ax.plot(
                        *(segment - origin).T,
                        color="steelblue",
                        label="Reference centerline",
                    )
                    for a, b in zip(segment[:-1], segment[1:]):
                        delta = b - a
                        normal = np.array([-delta[1], delta[0]]) / np.linalg.norm(delta)
                        cross = (
                            np.array(
                                [
                                    a - normal * config.corridor_half_width_m,
                                    a + normal * config.corridor_half_width_m,
                                ]
                            )
                            - origin
                        )
                        ax.plot(*cross.T, color="steelblue", alpha=0.2)
        for obj in fusion.all_objects:
            if obj["position"] is None:
                continue
            position = np.array([obj["position"]["x"], obj["position"]["y"]]) - origin
            color = "darkorange" if obj["is_relevant"] else "gray"
            ax.scatter(*position, color=color)
            ax.annotate(
                obj["id"],
                position,
                xytext=(4, 3),
                textcoords="offset points",
                fontsize=8,
            )
        if (
            not quality["reference_path_usable"]
            and config.retain_nearby_without_reference
        ):
            ax.add_patch(
                plt.Circle(
                    (0, 0),
                    config.lookahead_m,
                    fill=False,
                    linestyle=":",
                    color="gray",
                    label="Proximity fallback radius",
                )
            )
        ax.scatter([], [], color="darkorange", label="relevant")
        ax.scatter([], [], color="gray", label="not selected")
        ax.legend()
    else:
        ax.text(
            0.5,
            0.5,
            "No compatible ego/tracking geometry",
            ha="center",
            transform=ax.transAxes,
        )
    ax.set(
        xlabel="World X relative to ego [m]",
        ylabel="World Y relative to ego [m]",
        title="All current tracks and relevance selection",
    )
    ax.set_aspect("equal", adjustable="datalim")
    ax.grid(alpha=0.2)
    fig.tight_layout()
    return fig


def _speed_series(samples, end_ns, max_age_s, get_speed):
    """Break plot lines across time gaps or missing measurements."""
    times, speeds = [], []
    previous = None
    for sample in samples:
        t = (sample.source_ns - end_ns) / 1e9
        if previous is not None and not 0 < t - previous <= max_age_s:
            times.append(t)
            speeds.append(np.nan)
        value = finite(get_speed(sample))
        times.append(t)
        speeds.append(value if value is not None else np.nan)
        previous = t
    return times, speeds


def plot_history(run, config):
    """Plot ego speed and the first five relevant object histories, as in the notebook."""
    window = run.window
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)

    def ego_speed(sample):
        x = finite(sample.data.get("longitudinal_velocity"))
        y = finite(sample.data.get("lateral_velocity"))
        return np.hypot(x, y) if x is not None and y is not None else None

    axes[0].plot(
        *_speed_series(
            window.samples.get("ego", []),
            window.end_ns,
            config.max_age_s,
            ego_speed,
        ),
        label="Ego",
    )
    axes[0].set_ylabel("Ego [m/s]")
    for obj in run.fusion.llm_input["objects"][:5]:
        uid = obj["track_id"]

        def object_speed(sample, track_id=uid):
            return next(
                (
                    o.get("speed_xy_mps")
                    for o in sample.data.get("objects", ())
                    if o["object_id"] == track_id
                ),
                None,
            )

        axes[1].plot(
            *_speed_series(
                window.samples.get("tracks", []),
                window.end_ns,
                config.max_age_s,
                object_speed,
            ),
            ".-",
            markersize=2,
            label=obj["id"],
        )
    axes[1].set(
        xlabel="Source time relative to snapshot end [s]",
        ylabel="Objects [m/s]",
        title="Speed histories of the first five relevant objects",
    )
    duration_s = (window.end_ns - window.start_ns) / 1e9
    for ax in axes:
        ax.axhline(
            config.stationary_speed_mps,
            color="red",
            linestyle=":",
            label="Low-speed threshold",
        )
        ax.axvspan(-duration_s, 0, alpha=0.05, color="blue")
        ax.grid(alpha=0.2)
        ax.legend()
    fig.tight_layout()
    return fig


def plot_camera(run):
    fig, ax = plt.subplots(figsize=(12, 5))
    if run.window.camera_rgb is not None:
        ax.imshow(run.window.camera_rgb)  # Already RGB; no BGR channel swap needed.
    else:
        ax.text(
            0.5,
            0.5,
            "No front camera image in the main window",
            ha="center",
            transform=ax.transAxes,
        )
    status = run.fusion.llm_input["front_camera"].get("status", "unknown")
    ax.set_title(f"Latest front-center image – status: {status}")
    ax.axis("off")
    fig.tight_layout()
    return fig


def run_snapshot(
    scene_alias="scene2",
    *,
    end_time=None,
    snapshot_s=None,
    duration_s=5.0,
    history_s=0.0,
    config=None,
    output_dir=None,
    show_plots=True,
):
    """One call for data, JSON, an RGB image, and all three notebook plots.

    Provide exactly one of end_time or snapshot_s.
    Without output_dir, create a new subdirectory in the project's dump folder.
    """
    config = config or FusionConfig()
    scene = load_scene(
        scene_alias, description=False, config_path=PROJECT_ROOT / "scenes/scenes.yml"
    )
    if output_dir is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        output_dir = PROJECT_ROOT / "dump" / f"{scene_alias}_snapshot_{stamp}"

    # 1. Load once, fuse the data, and save JSON plus the front camera image.
    run = extract_llm_snapshot(
        scene.paths,
        end_time=end_time,
        snapshot_s=snapshot_s,
        duration_s=duration_s,
        history_s=history_s,
        config=config,
        output_dir=output_dir,
    )

    # 2. Generate all three plots and save them as PNG files.
    figures = {
        "plot_objects": plot_objects(run, config),
        "plot_history": plot_history(run, config),
        "plot_front_camera": plot_camera(run),
    }
    folder = run.paths["llm_input"].parent
    for name, figure in figures.items():
        path = folder / f"{name}.png"
        figure.savefig(path, dpi=150, bbox_inches="tight")
        run.paths[name] = path

    # 3. Print JSON before plt.show() waits for the plot windows to close.
    print(f"Output directory: {folder}")
    print(
        f"Objects: {len(run.fusion.all_objects)} total, "
        f"{len(run.fusion.llm_input['objects'])} relevant"
    )
    print(
        json.dumps(run.fusion.llm_input, indent=2, ensure_ascii=False, allow_nan=False)
    )
    if show_plots:
        plt.show()
    else:
        for figure in figures.values():
            plt.close(figure)
    return run


if __name__ == "__main__":
    # Adjust only this call for your scene.
    result = run_snapshot(
        scene_alias="scene2",
        end_time="2026-06-17 08:04:41.623580789+00:00",
        duration_s=5.0,
        history_s=0.0,
        show_plots=True,
    )
    # Alternative: omit end_time and use scene_alias="scene1", snapshot_s=27.2.
