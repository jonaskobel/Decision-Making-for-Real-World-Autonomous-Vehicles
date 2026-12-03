# LLM Pipeline

Diese Erweiterung verarbeitet gespeicherte Scene-Pipeline-Samples. Versionierte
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

## Minimal input and action-only output

`experiments/configs/compact_actions_v1.yaml` selects one new `minimal_facts_v1`
variant with `compact_advisor_v1` and `compact_actions_v1`. It reuses the seven
existing maneuver codes, returning only `{"action":"WAIT"}` (or another allowed
action). No scene labels, reason codes, object references or explanations are
requested in the answer. The schema validates the single field without entering
the model prompt. Both existing models use `max_tokens: 64`, thinking disabled
and the previous temperature of 0.2.

Input uses one short line per section and selected object. For example:

```text
ego v=0 gear=DRIVE wait>=5
left same_dir=true legal=true rear_safe=false
camera attached=true age=0.05
objects:
O1 car f=12.3 l=-0.2 v=0 vx=0 stop>=5 block=true
```

Unknown mapping fields and entirely unknown sections are omitted; the system
defines missing information as unknown. Known false/zero values remain. Signed
forward/left coordinates and longitudinal ground velocity retain their signs.
`stop>=` / `wait>=` preserve observed lower bounds; false bound flags remain
explicit. Numbers use three significant digits; source files and saved run
snapshots keep their original precision. Distance is omitted only when both
planar coordinates exist. Available route/lane facts, signal observations,
planner-reference distinction, camera attachment/age, geometry availability and
uncertain-exclusion counts remain. Positional arrays keep null placeholders.

Absolute times, topics, schema versions, planner world geometry, repeated
definitions/relevance reasons and empty activity cues are omitted from this
presentation. No lanes or scene labels are inferred by the formatter. Original
SampleData and existing variants are unchanged. Preview, field guide and measured
text token counts: [compact_actions_v1](../../experiments/previews/compact_actions_v1/README.md).

Inspect a prompt directly, without model loading or output writes:

```python
experiment = load_config(PROJECT_ROOT / "experiments/configs/compact_actions_v1.yaml")
prompt = PromptBuilder(experiment.resources).build(loaded_sample, experiment.variants[0])
print(prompt.text)
```

Restart an already running notebook kernel before selecting the newly registered
template, then reload the experiment configuration.

Run the new experiment through the existing repeat runner when ready (from the
repository root):

```bash
python runs/run_001.py \
  --sample samples/samples_profile_mvp/training \
  --models compact_actions_v1 \
  --n-runs 5
```

Old v2/v3 annotations belong to a different action-set contract and are reported
as incompatible. Create separate action-only references if semantic accuracy is
to be scored. A shorter prompt/output does not establish runtime or accuracy
improvements; image processing and generation still need a measured model run.

## Five-action compact variant

Use `experiments/configs/compact_actions_v2.yaml` with the new registered
`minimal_facts_v2` template, `compact_advisor_v2` and `compact_actions_v2`:

```text
WAIT
STOP
CONTINUE_ROUTE
CONSIDER_PASSING_LEFT
CONSIDER_PASSING_RIGHT
```

PASSING now includes bypass candidates using an adjacent lane or other driveable
side space. The model chooses a side without separately classifying a lane-change
action. CONSIDER still proposes a planner check, rather than execution. The
short system/action instructions and strict schema use this five-action contract;
the answer remains only `{"action":"CODE"}`. `minimal_facts_v2` reuses the same
sparse-facts renderer, preserving scene/lane/object evidence and image handling.
The older seven-action variant remains available for comparisons.

Full example text and compact facts for the previously run single sample:
[compact_actions_v2 preview](../../experiments/previews/compact_actions_v2/README.md).
The two models keep max_tokens=64, temperature=0.2 and thinking disabled.
Use `--models compact_actions_v2` in the single-sample command; do not pass the
training root unless a complete training batch is intended. Restart an existing
notebook kernel and reload configuration before selecting the new template ID.
References must identify the new action set; old annotations are not migrated.

## Readable scene prompt

`experiments/configs/readable_actions_v1.yaml` pairs the new `readable_scene_v1`
template with `readable_advisor_v1` and `readable_actions_v1`. It generates the
approved line-oriented English prompt directly from `LoadedSample.data`:

```text
EGO
speed 1.7m/s
waiting for 0.0s
objects blocking: O2, O4

OBJECTS

id O1: car
0.8m behind
3.3m left
total speed: 10.0m/s
velocity along ego heading: +10.0m/s
stationary for 0s
ego relation: nearby, predicted path near corridor
```

Every selected object gets a block; identities and order stay unchanged.
Relevance terms are descriptive aliases of the existing selection reasons, not
newly inferred causes. They appear under `ego relation:`, including `nearby`
when supplied. Trigger objects get a separate line, `This object triggered the
sample.`, describing sample generation rather than model execution.
Optional route/left-lane facts appear as readable lines
when known, including explicit yes/no and zero. Unknown optional fields and
irrelevant export metadata are omitted. Known object lanes, conflict flags and
nonempty activity cues remain available. Signal text distinguishes planner
references, measured stop-line distance and an ego-associated color; otherwise
ego's signal state remains explicitly unknown.

Ordinary measurements use one decimal; sub-resolution nonzero values keep
their sign and a significant digit. Positive duration lower bounds are truncated
conservatively to two decimal places, or finer for tiny values, and use
`at least`. Exact source precision remains in SampleData and normal run snapshots.
The renderer never modifies the source. The previous compact variants retain
their formats and resources.

```python
experiment = load_config(PROJECT_ROOT / "experiments/configs/readable_actions_v1.yaml")
prompt = PromptBuilder(experiment.resources).build(loaded_sample, experiment.variants[0])
print(prompt.text)
```

Use `--models readable_actions_v1` in the existing single-sample runner command.
Restart an existing notebook kernel and reload configuration to register the
new template. The config uses the same two models, 64 output tokens,
temperature=0.2 and thinking disabled. Answers still contain exactly one of the
five action codes in `{"action":"CODE"}`; separate references must identify
`readable_actions_v1`. No annotation migration is performed.

Complete scene2.1 example and usage:
[readable_actions_v1 preview](../../experiments/previews/readable_actions_v1/README.md).

## One line per readable object

Use `experiments/configs/readable_actions_single_line_v1.yaml` for the additional
`readable_scene_single_line_v1` template. It uses the same readable system prompt,
five-action set, measurements and descriptive terms, but places every complete
object block on one line:

```text
OBJECTS
id O1: car 0.8m behind 3.3m left total speed: 10.0m/s velocity along ego heading: +10.0m/s stationary for 0s ego relation: nearby, predicted path near corridor
```

For a trigger object, `This object triggered the sample.` follows its facts on
the same line. Other section headings and bodies retain the readable layout;
EGO, optional route/lane context, traffic signals, ACTIONS and OUTPUT remain
separate sections. The original `readable_scene_v1` template still renders one
measurement per line. Both versions use the same response schema and references.

Select `--models readable_actions_single_line_v1` in the existing single-sample
command. This config selects only the new layout, with the same two models,
64 output tokens, temperature 0.2 and thinking disabled. Restart an existing
notebook kernel and reload configuration before using the new registered ID.

Complete preview and measured token counts:
[readable single-line preview](../../experiments/previews/readable_actions_single_line_v1/README.md).

## Periodic samples with data only

From the repository root, run all samples in
`samples/samples_profile_periodic_text_only` five times with each of
`qwen35_9b` and `gemma4_12b`:

```bash
python runs/run_002_text_only.py
```

The runner reuses `runs/run_001.py` and loads/unloads weights once per scene and
model. It uses `readable_actions_single_line_text_only_v1.yaml`: the same readable
facts, action set, and generation settings as the camera experiment, with
`include_image: false`. Models receive no front-camera image; prompts explicitly
say to use the scene description only. Source images and annotations remain in
the sample directories, while new run snapshots contain no camera image.

Optional `--samples`, `--config` / `--models`, `--n-runs`, and `--run-id` work as
in the shared runner. Image-enabled configurations are rejected. Outputs use
`sample_.../llm_runs/<experiment>_rep001/` through `rep005` by default. Re-running
the script creates a new batch and does not delete previous results.

## Repeat scene samples with separate startup timing

The new runner keeps the scene → model → repetition → sample → prompt-variant
loops visible in `dev/run_repeated.py`. For example, from the project directory:

```bash
python dev/run_repeated.py \
  --sample samples/samples_profile_mvp/training \
  --models scene_labels_v3 \
  --n-runs 5
```

`--sample` / `--samples` accepts one or more sample directories or parent roots.
`--config` is an alias for `--models`; either accepts a configuration name or
YAML path. `--run-id` optionally supplies the experiment prefix. `n_runs` defaults
to 1 and must be a positive integer. Every configured model and prompt variant
runs; total requests are samples × repetitions × models × variants.

Samples are grouped by scene ID within the same export directory and sorted by
their numeric decision timestamp. Thus t0 and t0+n are different samples of a
scene, while repetitions reuse the exact prompt text and frozen image bytes.
Different export directories remain separate even when their scene IDs match.

For each scene/model pair, the runner creates a session, measures `session.load()`
once, executes all repetitions, then unloads in `finally`. Preparation precedes
model loading. Startup excludes the factory's backend import/session creation.
Per-request `result.json.elapsed_s` includes image decoding, input preparation
and generation; it excludes startup, validation and output writing. No warmup,
seed reset or conversation history is added by this runner.

Outputs retain the existing layout:

```text
sample_.../llm_runs/<experiment>_rep001/
├── repeat_context.json
├── prepared.json
├── prompts/<variant>/...
├── models/<model>/<variant>/result.json
├── models/<model>/<variant>/validation.json
├── review.md
└── completed.json
```

`repeat_context.json` records scene/export, sample timestamp, repetition and
startup-session references. Each scene/model has one canonical
`startup_<model-config-id>.json`, stored in that scene's earliest sample's first
repetition root. It contains `startup_s`, model identity and load diagnostics.
Other repetitions refer to the same record; they do not represent fresh startups.
Reviews and completion markers are written after all configured models finish.
Existing annotations and run directories are preserved. Startup or file errors
propagate after cleanup; unfinished roots have no completion marker. Generation
errors retain partial output and allow subsequent requests to continue.

Each request log also shows the validated decision, for example
`inference=7.985 s status=ok action=CONSIDER_PASSING_LEFT`. The runner reuses
the parsed validation result, including legacy `recommendation` contracts.
`action=INVALID` means generation or schema validation failed; `action=N/A`
means a valid custom contract has no action/recommendation field. Raw answers
and validation details remain in their existing output files. This applies to
both `dev/run_repeated.py` and `runs/run_001.py`. An already running Python
process keeps its loaded code; the added field takes effect on a new start.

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
