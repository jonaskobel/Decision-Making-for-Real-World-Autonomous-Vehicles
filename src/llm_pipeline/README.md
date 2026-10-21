# LLM Pipeline

Diese Erweiterung verarbeitet gespeicherte Scene-Pipeline-Samples. Vier
Python-Templates erzeugen dynamische Prompt-Strings aus denselben relevanten
Objekten, einem versionierten System-Prompt und einem gemeinsamen Aktionsset.

Die vollständige Beschreibung steht in [ARCHITEKTUR.md](ARCHITEKTUR.md).
Die vorgelagerte Sample-Erzeugung beschreibt
[Scene Pipeline](../scene_pipeline/ARCHITEKTUR.md).

## Einstieg

Alle Befehle im Repository ausführen. Ein konkretes Sample oder einen einzelnen
Scene-Lauf wählen. Enthalten mehrere historische Läufe dieselbe Sample-ID,
einen davon ausdrücklich auswählen.

```bash
export PYTHONPATH=src

# Prompts, Bildkopie und Review erzeugen; keine Modelle laden.
python -m llm_pipeline prepare --config experiments/configs/baseline.yaml --samples samples/demo_scene1/20261021T101149_862941Z

# Alle vier Varianten mit beiden konfigurierten Modellen testen.
python -m llm_pipeline run --config experiments/configs/baseline.yaml --samples samples/demo_scene1/20261021T101149_862941Z
```

Die erzeugten Run-Verzeichnisse werden ausgegeben. Ausgaben liegen unter
`sample_.../llm_runs/<run_id>/`. Jeder Aufruf erzeugt einen neuen Lauf.
`--run-id experiment_01` vergibt einen expliziten Namen; bestehende Läufe
werden nicht überschrieben.

Beim ersten Vorbereiten entsteht im Sample-Ordner eine leere
`ground_truth.yaml`. Diese manuell ausfüllen. Der nächste Modelllauf übernimmt
eine Kopie davon. Bereits gespeicherte Antworten lassen sich nachträglich neu
gegenüberstellen:

```bash
python -m llm_pipeline validate /pfad/zum/sample/llm_runs/run_id

# Review auch für ein Sample ohne Modellantwort erzeugen:
python -m llm_pipeline review /pfad/zum/sample
```

Die Beispielkonfiguration verwendet Qwen3.5-9B und Gemma-4-12B entsprechend
den vorhandenen Wrappern in `src/models/`. Modellläufe benötigen deren
MLX-/mlx-vlm-Umgebung auf unterstützter Hardware und die Modellgewichte.
Die erste tatsächliche Ausführung kann einen Download der Gewichte auslösen.
`prepare`, `review`, `validate` und die Tests benötigen keine Gewichte.

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s src -p 'test_*.py' -v
```

Die Modell-Lebenszyklen werden durch kontrollierte Testmodelle geprüft.
Diese Tests ersetzen keinen tatsächlichen Inferenztest der installierten
MLX-Version und Modellgewichte.
