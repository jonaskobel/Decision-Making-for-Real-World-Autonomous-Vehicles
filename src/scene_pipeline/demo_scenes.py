"""Verarbeite die mit SCENE ausgewählte Szene und speichere bestätigte LLM-Samples.

Direkt aus dem Repository starten:
    python src/scene_pipeline/demo_scenes.py
    python src/scene_pipeline/demo_scenes.py --output /tmp/scene_demo

Jeder Standardlauf erhält einen eigenen Ausgabeordner unter samples/demo_<SCENE>/.
"""

from __future__ import annotations

# Szenenname aus scenes/scenes.yml; zum Wechseln beispielsweise "scene2" eintragen.
SCENE = "scene1"

import sys

# Beim direkten Start darf das lokale types.py nicht die Standardbibliothek verdecken.
if __name__ == "__main__" and not __package__:
    sys.path.pop(0)

import argparse
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

# Ermöglicht den direkten Aufruf ohne Installation und unabhängig vom Arbeitsordner.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from scene_pipeline import PipelineConfig, SampleWriter, ScenePipeline, TimeFrame


def main(output_dir: str | Path | None = None, *, plots: bool = True) -> Path:
    """Lade die globale SCENE, prüfe Trigger und exportiere bestätigte Samples.

    Args:
        output_dir: Zielverzeichnis. Ohne Angabe wird ein neuer Ordner mit
            UTC-Zeitstempel unter samples/demo_<SCENE>/ angelegt.
        plots: Erzeuge zusätzlich den Gesamtplot und den Relevanzplot als HTML.

    Returns:
        Absoluter Pfad des Ausgabeordners mit Samples und events.jsonl.
    """
    if output_dir is None:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        output_dir = PROJECT_ROOT / "samples" / f"demo_{SCENE}" / run_id
    output_dir = Path(output_dir).expanduser().resolve()

    from scene_pipeline.config import AnalysisConfig

    # Keine Zeitbegrenzung: die gesamte Aufnahme wird untersucht.
    config = PipelineConfig(
        timeframe=TimeFrame(),
        observation_duration_s=5.0,
        analysis=AnalysisConfig(maneuver_context_radius_m=30.0),
    )
    pipeline = ScenePipeline(config, plots=plots)
    writer = SampleWriter(output_dir)
    scenes_file = PROJECT_ROOT / "scenes" / "scenes.yml"

    print(
        f"Starte {SCENE}: gesamte Aufnahme, fünf Sekunden Beobachtungsdauer.",
        flush=True,
    )
    print(f"Ausgabe: {output_dir}", flush=True)
    started = perf_counter()
    sample_count = 0

    with closing(pipeline.iter_samples(SCENE, config_path=scenes_file)) as samples:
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Eigenes Ausgabeziel für diesen Lauf."
    )
    parser.add_argument(
        "--no-plots",
        action="store_true",
        help="Nur JSON, Kamerabild und Manifest exportieren.",
    )
    args = parser.parse_args()
    main(output_dir=args.output, plots=not args.no_plots)
