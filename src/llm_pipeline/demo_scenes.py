"""Teste LLM-Promptvarianten an den gespeicherten Samples der globalen SCENE.

Direkt aus dem Repository oder einem anderen Arbeitsordner starten:
    python src/llm_pipeline/demo_scenes.py
    python src/llm_pipeline/demo_scenes.py --run-models
    python src/llm_pipeline/demo_scenes.py --samples /pfad/zum/sample_...

Standardmäßig wird der neueste Szenenlauf mit abgeschlossenen Samples unter
samples/demo_<SCENE>/ verwendet. Ohne aktivierte Modellläufe entstehen nur
Prompts und Reviews. Die Ergebnisse liegen jeweils unter sample_.../llm_runs/.
Ein ROS-Bag wird hier nicht erneut verarbeitet.
"""

from __future__ import annotations

# Zum Wechseln der gespeicherten Szene beispielsweise "scene2" eintragen.
SCENE = "scene1"

# True führt zusätzlich alle konfigurierten Modelle aus und entlädt sie danach.
RUN_MODELS = True

import sys

# Beim direkten Start darf das lokale types.py nicht die Standardbibliothek verdecken.
if __name__ == "__main__" and not __package__:
    sys.path.pop(0)

import argparse
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from llm_pipeline.config import load_config
from llm_pipeline.pipeline import LLMPipeline
from llm_pipeline.sample_loader import discover_samples

# Optional einen bestimmten Sample-Ordner oder Szenenlauf fest vorgeben.
# None wählt automatisch den neuesten Lauf mit abgeschlossenen Samples.
SAMPLES_DIR: str | Path | None = None
EXPERIMENT_CONFIG = PROJECT_ROOT / "experiments" / "configs" / "baseline.yaml"


def latest_sample_run(scene: str) -> Path:
    """Finde den neuesten Szenenlauf mit mindestens einem vollständigen Sample.

    Args:
        scene: Szenenname, beispielsweise scene1 oder scene2.
    Returns:
        Absoluter Pfad des jüngsten passenden UTC-Zeitstempelordners.
    Raises:
        FileNotFoundError: Es gibt noch keine abgeschlossenen Samples dieser Szene.
    """
    directory = PROJECT_ROOT / "samples" / f"demo_{scene}"
    runs = {
        manifest.parent.parent
        for manifest in directory.glob("*/sample_*/manifest.json")
        if (manifest.parent / "scene.json").is_file()
    }
    if not runs:
        raise FileNotFoundError(
            f"Keine abgeschlossenen Samples für {scene} unter {directory}. "
            "Zuerst scene_pipeline/demo_scenes.py für diese Szene ausführen "
            "oder einen bestehenden Sample-Ordner mit --samples angeben."
        )
    return max(runs, key=lambda path: path.name)


def main(
    samples_dir: str | Path | None = None,
    *,
    run_models: bool | None = None,
    config_path: str | Path | None = None,
) -> tuple[Path, ...]:
    """Bereite Varianten vor und führe optional die konfigurierten Modelle aus.

    Args:
        samples_dir: Sample- oder Szenenlaufordner. Ohne Angabe gilt SAMPLES_DIR;
            bei None wird der neueste abgeschlossene Lauf der SCENE gewählt.
        run_models: Überschreibt RUN_MODELS; None verwendet die globale Einstellung.
        config_path: Experiment-YAML; ohne Angabe gilt EXPERIMENT_CONFIG.
    Returns:
        Absolute Pfade der neuen LLM-Läufe, jeweils im zugehörigen Sample-Ordner.
        Vorhandene Läufe bleiben erhalten.
    """
    selected_dir = samples_dir if samples_dir is not None else SAMPLES_DIR
    if selected_dir is None:
        selected_dir = latest_sample_run(SCENE)
    selected_dir = Path(selected_dir).expanduser().resolve()
    selected_config = Path(config_path or EXPERIMENT_CONFIG).expanduser().resolve()
    execute_models = RUN_MODELS if run_models is None else run_models

    samples = discover_samples([selected_dir])
    config = load_config(selected_config)
    pipeline = LLMPipeline(config)

    print(f"Samples aus: {selected_dir}", flush=True)
    print(f"Experiment-Konfiguration: {selected_config}", flush=True)
    print(
        f"{len(samples)} Samples, {len(config.variants)} Promptvarianten.",
        flush=True,
    )
    mode = "Modellläufe aktiviert" if execute_models else "Nur Prompts und Reviews"
    print(f"Modus: {mode}", flush=True)

    started = perf_counter()
    outputs = pipeline.run(samples, run_models=execute_models)
    for output in outputs:
        print(f"LLM-Lauf: {output}", flush=True)
        print(f"Review: {output / 'review.md'}", flush=True)
    print(
        f"Verarbeitung abgeschlossen: {len(outputs)} LLM-Läufe, "
        f"{perf_counter() - started:.1f} Sekunden. "
        "Den Ausführungsstatus zeigt completed.json im jeweiligen Laufordner.",
        flush=True,
    )
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--samples", type=Path, help="Bestimmtes Sample oder Szenenlauf."
    )
    parser.add_argument("--config", type=Path, help="Andere Experiment-Konfiguration.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--run-models",
        dest="run_models",
        action="store_true",
        help="Alle konfigurierten Modelle laden, testen und wieder entladen.",
    )
    mode.add_argument(
        "--prepare-only",
        dest="run_models",
        action="store_false",
        help="Nur Prompts und Reviews erzeugen, auch wenn RUN_MODELS=True ist.",
    )
    parser.set_defaults(run_models=None)
    args = parser.parse_args()
    main(samples_dir=args.samples, run_models=args.run_models, config_path=args.config)
