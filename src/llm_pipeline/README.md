# LLM Pipeline

Diese Erweiterung verarbeitet gespeicherte Scene-Pipeline-Samples. Vier
Python-Templates erzeugen dynamische Prompt-Strings aus denselben relevanten
Objekten, einem versionierten System-Prompt und einem gemeinsamen Aktionsset.

Die vollständige Beschreibung steht in [ARCHITEKTUR.md](ARCHITEKTUR.md).
Die vorgelagerte Sample-Erzeugung beschreibt
[Scene Pipeline](../scene_pipeline/ARCHITEKTUR.md).

Für Linux/NVIDIA gibt es die separate
[`baseline_rtx5080.yaml`](../../experiments/configs/baseline_rtx5080.yaml).
Die `_cuda`-IDs laden Qwen3.5, Gemma4, Ministral3, InternVL3.5,
LLaVA-OneVision und MiniCPM-V direkt über PyTorch/Transformers. Die bisherigen
Mac-IDs bleiben erhalten. [Modellliste, alle Optionen und Downloadanleitung](../../docs/RTX5080_MODELS.md).
Standardmäßig werden nur bereits lokal heruntergeladene Gewichte geladen.

Die sechs zusätzlichen `_gguf`-Modelle sind ebenfalls über denselben
Pipeline-Einstieg registriert. Die Konfigurationen
[`large_models_text.yaml`](../../experiments/configs/large_models_text.yaml) und
[`large_models_image.yaml`](../../experiments/configs/large_models_image.yaml)
verwenden den GGUF-Adapter mit lokaler llama.cpp-Laufzeit und erlaubter
CPU-Auslagerung. [Modellliste, Einrichtung und Startbefehle](../../docs/LARGE_MODELS.md).

Neu erzeugte Samples können zusätzlich `data.extensions` enthalten.
`SampleLoader` erhält diese Daten und bietet gespeicherte Bildpfade über
`loaded.images` an; `loaded.image` bleibt das Frontbild. Alle bisher registrierten
Templates erhalten weiterhin die alte Datenansicht: zusätzlicher Kontext,
Historie und Seitenbilder verändern ihre Prompttexte oder Bildanhänge nicht.
Für spätere Experimente kann ein ausdrücklich registriertes
`Template(..., include_extensions=True)` auf den gespeicherten Kontext zugreifen.
Das aktiviert noch keine Mehrbild-Inferenz. Vorbereitete Läufe kopieren vorhandene
Seitenbilder als Datenartefakte; das bisherige Modell erhält weiterhin nur das
Frontbild gemäß `include_image`.

## Drei kontrollierte Kontext-Beispiele für scene2.1

Die Starter erzeugen jeweils ein Sample und einen sichtbaren Beispielprompt,
ohne Modelle zu laden oder Annotationen anzulegen:

```bash
python runs/scene_run_compact_history.py
python runs/scene_run_balanced_objects.py
python runs/scene_run_structured_history.py
```

| Starter | Szenenprofil | Neue Darstellung |
|---|---|---|
| `scene_run_compact_history.py` | `profile_02` | kompakter aktueller Zustand plus kurze Historie |
| `scene_run_balanced_objects.py` | `profile_balanced_context` | kompakter aktueller Zustand mit ausgewogenerer Auswahl, ohne Historie |
| `scene_run_structured_history.py` | `profile_balanced_context` | gegliederter Prompt mit Auswahlgruppen und kurzer Historie |

Standardmäßig verwenden die Starter `context_maneuvers_v1` mit fünf Aktionen.
Mit `--prompt-version 2` verwenden sie `HALT` für Anhalten oder Stehenbleiben
und `ABSTAIN` für unzureichende Evidenz. Beide Versionen geben `action`, aktuelle
`supporting_object_ids` und eine kurze `reason` aus. Die Experimentdateien für
Previews enthalten `models: []`.

Ohne Zeitoption wird das erste bestätigte Sample der Szene verwendet. Die
Triggerparameter und das 5-s-Fenster sind in beiden Profilen gleich. Ist die
externe Platte aus `scenes/scenes.yml` nicht verfügbar, wird für `scene2.1` der
vorhandene lokale Ordner `~/Documents/Semesterarbeit/scen2/scen2.1` verwendet.
Explizite Eingaben und ein gemeinsamer Vergleichszeitpunkt sind ebenfalls möglich:

```bash
python runs/scene_run_compact_history.py --prompt-version 2 --timestamp-ns 1781682474680247877 --no-plots
python runs/scene_run_balanced_objects.py --prompt-version 2 --timestamp-ns 1781682474680247877 --no-plots
python runs/scene_run_structured_history.py --prompt-version 2 --timestamp-ns 1781682474680247877 --no-plots
```

`--timestamp-ns` wählt einen absoluten inklusiven Empfangszeitpunkt. Alternativ
wählt `--offset-s` den Abstand zum ersten Empfang auf einem ausgewählten Topic.
`--bag` gibt einen Aufnahmepfad vor.
`--output` muss ein neues Verzeichnis benennen. Standardmäßig liegt jeder Lauf
in einem eigenen Ordner unter `samples/prompt_previews/`. Dort stehen `prompt.txt`,
`response_schema.json`, `prompt_provenance.json`, aufgelöste Experiment- und
Szenenkonfiguration sowie `preview.json`; der Sample-Unterordner enthält die
Szenendaten und verfügbaren Kamerabilder. Nur das Frontbild wird angehängt.

Die kurze Historie wählt tatsächliche Beobachtungen ungefähr 4 s und 2 s vor der
Entscheidung. Tatsächliches Alter und fehlende Beobachtungen bleiben sichtbar.
Zuordnung erfolgt über Track-IDs; im Prompt stehen ausschließlich aktuelle
Kurz-IDs. v2 zeigt eine Zeile pro direktem Entscheidungsobjekt und verwendet
für historische Positionen den aktuellen Ego-Bezug bei einem gemeinsamen
Weltframe (`map` oder `odom`). Ist der Framebezug unbekannt, bleibt eine
beobachtete Geschwindigkeit nutzbar. Die Alter bezeichnen Zeitpunkte der
gespeicherten Szenenzustände. Der Prognoseblock fasst räumliche Korridornähe
und Status der zeitlichen Konfliktprüfung separat zusammen.

Das kombinierte Beispiel verändert sowohl Auswahl als auch Darstellung und
Historienumfang. Die drei Previews sind deshalb Anschauungsbeispiele, kein
Nachweis eines kausalen Qualitätsvorteils einer einzelnen Änderung.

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

Mit `--models <ID> ...` lässt sich eine Teilmenge der Modelle aus der gewählten
YAML ausführen. `--limit N` begrenzt die entdeckten Samples vor der Ausführung.
Diese Optionen gelten für `prepare` und `run` mit allen Modell-Backends.
Ein Modellfehler führt bei `run` zu Exitcode 1; Details stehen im gespeicherten
Lauf unter `completed.json` und den Modell-Ergebnissen.

## Compact scene labels (v2)

Use `experiments/configs/scene_labels_v2.yaml` for the nine-code output contract.
It pairs `semantic_maneuvers_v2` with `semantic_advisor_v2`, the existing factual
templates and the new `maneuver_alternatives_v2` / `staged_assessment_v2` templates.
The builder rejects incompatible system/template combinations explicitly.

```python
from llm_pipeline.config import load_config
from llm_pipeline.prompting.builder import PromptBuilder

experiment = load_config(PROJECT_ROOT / "experiments/configs/scene_labels_v2.yaml")
variant = experiment.variants[0]
prompt = PromptBuilder(experiment.resources).build(loaded_sample, variant)
```

After updating code in a running notebook, restart its kernel and rerun the
imports and configuration cells. Existing `experiment` / `variant` objects keep
their old resource references until they are recreated.

The loader validates the declared object schema. It does not require v1 field
names; sample-local object IDs are bound only when `supporting_object_ids` exists.
New v2 annotation drafts contain all nine required fields. Existing annotations
are preserved, and a v1 annotation is reported as incompatible with a v2 run.
Complete v2 references require all nine fields with schema-valid codes; accepted
sets of alternative hypotheses are not yet supported by the comparison workflow.
This integration validates output structure, not the model's scene understanding.

## Coded alternative assessments (v3)

Use `experiments/configs/scene_labels_v3.yaml` to add two scalar codes,
`justify_left` and `justify_right`, to the nine scene-label fields. Each side
reports either a planner candidate or its concrete exclusion. This exposes why
the model chose to stay behind an obstruction rather than evaluate a bypass.

| Code | Meaning |
|---|---|
| `CANDIDATE` | Plausible path worth evaluating; no execution clearance claimed. |
| `ACTOR_CHECK` | Candidate requiring assessment of an observed actor. |
| `NO_SPACE` | No usable lateral space, such as a curb boundary. |
| `BLOCKED` | An observed obstruction prevents using the path. |
| `RESTRICTED` | An established restriction applies to ego. |
| `ROUTE_MISMATCH` | Supported direction or route requirements exclude the path. |
| `CONFLICT` | An established interaction excludes the alternative now. |
| `PRIORITY` | A red/stop cue, priority crossing or queue requires staying behind. |
| `NOT_NEEDED` | Normal route following needs no local bypass. |
| `NO_PATH_EVIDENCE` | No plausible path established; requires an uncertain side label and a guess. |

Both `CANDIDATE` and `ACTOR_CHECK` require a `CONSIDER_*` action for a local
obstruction. Unknown rear clearance alone is not a veto. A same-direction
adjacent lane uses `CONSIDER_LANE_CHANGE_LEFT/RIGHT`; other driveable space uses
`CONSIDER_PASSING_LEFT/RIGHT`. Left wins the declared tie-break when both qualify.
A local-obstruction WAIT/STOP with either side still a candidate is invalid.

An excerpt of the proposed training sample 46 label is:

```yaml
action: CONSIDER_LANE_CHANGE_LEFT
reason_codes: LOCAL_OBSTRUCTION_BLOCKS_ROAD
justify_left: ACTOR_CHECK
justify_right: NO_SPACE
```

The source `scene2.1` reports an actor behind and to ego's left, with no confirmed
lane assignment or predicted conflict. The candidate therefore requires planner
interaction checks. This example does not certify a safe lane change.

V3 requires all eleven fields in a complete reference and preserves the lane
hypothesis rules. Its 27-line action file contains short model instructions and a
`response_schema_file` reference. The full schema is loaded from
`experiments/actions/schemas/semantic_maneuvers_v3.schema.json` for validation and
saved in each prepared prompt and its provenance. It is not sent to the model.
The YAML's short `output_instructions` replaces schema embedding. The loader
requires exactly one inline/file schema source; file references must stay inside
the action directory. Resources without a short override keep their original
schema-rendering behavior.
V1/v2 prompt formats and existing references retain their contracts. Selecting
the new config is explicit; reload notebook imports/configuration as described above.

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
