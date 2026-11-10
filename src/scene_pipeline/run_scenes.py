"""Verarbeite die Szenen aus SCENE oder eine mit --scene ausgewählte Szene.

Direkt aus dem Repository starten:
    python src/scene_pipeline/run_scenes.py
    python src/scene_pipeline/run_scenes.py --scene scene2 --output /tmp/scene_demo

Jeder Standardlauf erhält einen eigenen Ausgabeordner unter samples/demo_<SCENE>/.
"""

from __future__ import annotations
import sys

if __name__ == "__main__" and not __package__:
    sys.path.pop(0)
import argparse
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))
from scene_pipeline import PipelineConfig, SampleWriter, ScenePipeline, TimeFrame
from scene_pipeline.config import load_config
from scene_pipeline.cli import add_timestamp_argument
from scene_pipeline.io.timestamps import parse_manual_timestamp

# Aliase aus scenes/scenes.yml; werden ohne --scene nacheinander verarbeitet.
SCENE = ["scene1"]
RUN_PROFILE = "profile_02"
SCENE_TYPE = "scene1"
# RUN_PROFILE = None


def run_scene(
    scene: str, output_dir: str | Path | None = None, *, plots: bool = True,
    timestamp: str | int | None = None,
) -> Path:
    """Prüfe eine Szene und exportiere bestätigte Samples.

    Args:
        scene: Alias aus scenes/scenes.yml.
        output_dir: Zielverzeichnis. Ohne Angabe wird ein neuer Ordner mit
            UTC-Zeitstempel unter samples/demo_<SCENE>/ angelegt.
        plots: Erzeuge zusätzlich den Gesamtplot und den Relevanzplot als HTML.
        timestamp: Manueller Sample-Zeitpunkt; ohne Zeitzone gilt Europe/Berlin.

    Returns:
        Absoluter Pfad des Ausgabeordners mit Samples und events.jsonl.
    """

    # define sample output folder:
    if output_dir is None:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        output_dir = (
            PROJECT_ROOT / "samples" / f"{SCENE_TYPE}" / f"demo_{scene}" / run_id
        )
    output_dir = Path(output_dir).expanduser().resolve()

    from scene_pipeline.config import AnalysisConfig, StoppedVehicleConfig, QueueConfig

    if not RUN_PROFILE:

        config = PipelineConfig(
            timeframe=TimeFrame(),
            observation_duration_s=5.0,
            max_age_s=0.5,
            history_s=60,
            rearm_duration_s=1,
            tick_s=0.1,
            camera_topic="/edgar/sensor/camera/basler/fron",
            camera_info_topic="/edgar/sensor/camera/basler/fron",
            camera_max_age_s=0.5,
            require_camera=True,
            stopped=StoppedVehicleConfig(
                opening_angle_deg=30,
                radius_m=40,
                min_distance_m=1,
                max_stationary_speed_mps=0.3,
                min_stationary_duration_s=1,
                min_vehicle_count=1,
                require_corridor_overlap=True,
            ),
            queue=QueueConfig(
                enabled=False,
                min_following_vehicle_count=2,
                max_longitudinal_gap_m=15,
                lateral_tolerance_m=1.5,
                max_speed_mps=0.5,
            ),
            analysis=AnalysisConfig(
                opening_angle_deg=100,
                radius_m=60,
                corridor_half_width_m=1.5,
                horizon_s=5,
                ego_length_m=4.8,
                ego_width_m=2,
                maneuver_context_radius_m=30.0,
            ),
        )

    else:
        config = load_config(
            Path(__file__).resolve().parent / "params" / f"{RUN_PROFILE}.yml"
        )

    if timestamp is not None:
        config = replace(config, manual_timestamp_ns=parse_manual_timestamp(timestamp))
    pipeline = ScenePipeline(config, plots=plots)
    writer = SampleWriter(output_dir)
    scenes_file = PROJECT_ROOT / "scenes" / "scenes.yml"

    print(
        f"Starte {scene}: Beobachtungsdauer {config.observation_duration_s:g} Sekunden.",
        flush=True,
    )
    print(f"Ausgabe: {output_dir}", flush=True)
    started = perf_counter()
    sample_count = 0

    with closing(pipeline.iter_samples(scene, config_path=scenes_file)) as samples:
        for sample in samples:
            sample_path = writer.write(sample)
            sample_count += 1
            print(f"Sample {sample_count} gespeichert: {sample_path}", flush=True)

    writer.write_events(pipeline.events)
    print(
        f"Fertig: {pipeline.message_count} Nachrichten, {sample_count} Samples, "
        f"{perf_counter() - started:.1f} Sekunden Laufzeit.",
        flush=True,
    )
    print(f"Ereignisprotokoll: {output_dir / 'events.jsonl'}", flush=True)
    return output_dir


def main(
    output_dir: str | Path | None = None,
    *,
    plots: bool = True,
    scene: str | None = None,
    timestamp: str | int | None = None,
) -> list[Path]:
    """Verarbeite --scene oder alle Einträge aus SCENE nacheinander.

    Bei mehreren Szenen erhält jede einen Unterordner im angegebenen Ausgabeziel.
    Ohne Ausgabeziel verwendet jede Szene ihren eigenen Standardordner.
    timestamp wählt einen manuellen Zeitpunkt für genau eine Szene.
    Returns: Ausgabeordner der verarbeiteten Szenen.
    """
    scenes = [scene] if scene is not None else SCENE
    if not scenes:
        raise ValueError("SCENE muss mindestens einen Szenenalias enthalten")
    if timestamp is not None and len(scenes) != 1:
        raise ValueError("--timestamp requires exactly one scene")

    outputs = []
    for selected_scene in scenes:
        scene_output = output_dir
        if output_dir is not None and len(scenes) > 1:
            scene_output = Path(output_dir) / selected_scene
        outputs.append(run_scene(selected_scene, scene_output, plots=plots, timestamp=timestamp))
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scene", help="Einzelner Alias aus scenes/scenes.yml; sonst alle aus SCENE."
    )
    parser.add_argument(
        "--output", type=Path, help="Eigenes Ausgabeziel für diesen Lauf."
    )
    parser.add_argument(
        "--no-plots",
        action="store_true",
        help="Nur JSON, Kamerabild und Manifest exportieren.",
    )
    add_timestamp_argument(parser)
    args = parser.parse_args()
    main(output_dir=args.output, plots=not args.no_plots, scene=args.scene, timestamp=args.timestamp)
