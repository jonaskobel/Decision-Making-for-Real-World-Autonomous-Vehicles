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
