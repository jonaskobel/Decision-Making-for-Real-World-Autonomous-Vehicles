# Five-action compact prompt

The new `minimal_facts_v2` template is paired with `compact_advisor_v2` and
`compact_actions_v2`. It uses the existing sparse renderer with this exact
action vocabulary:

```text
WAIT
STOP
CONTINUE_ROUTE
CONSIDER_PASSING_LEFT
CONSIDER_PASSING_RIGHT
```

The two PASSING actions propose a planner check for bypassing a local
obstruction on the indicated side, using an adjacent lane or other driveable
space. They do not authorize execution. Output is a single JSON object such as
`{"action":"CONSIDER_PASSING_LEFT"}`; no reasons or scene-label fields.

- [Full prompt](prompt.txt), including system text, five-action policy and facts.
- [Compact facts](sample_data.txt) and [compact JSON data](compact_data.json).
- [Exact output schema](response_schema.json); validation only, not sent as text.
- [Preview provenance and token counts](preview.json).
- [Experiment config](../../configs/compact_actions_v2.yaml).
- [System prompt](../../system_prompts/compact_advisor_v2.md).
- [Action set](../../actions/compact_actions_v2.yaml).

This example uses the same training `countscen1.14/sample_09bd7c79caa54d44`
as the earlier single-sample run, with 17 relevant objects and its front image.
Scene/object/lane facts, the source data hash and image hash match v1. Unknown
mapping fields are omitted, false/zero and signed quantities remain, numbers
have three significant digits and `>=` retains observed duration lower bounds.
The original exports and saved model runs are preserved.

The full text is 1,009 Qwen tokens / 1,039 Gemma tokens for this one sample.
Measured directly with cached tokenizers, special tokens disabled, excluding
image tokens and chat wrappers. This is a text-format check, not a new model
run, runtime measurement or accuracy result. A front image is included by the
config when the experiment is run.

Run only this sample from the repository root:

```bash
python runs/run_001.py \
  --sample samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/countscen1.14/sample_09bd7c79caa54d44 \
  --models compact_actions_v2 \
  --n-runs 5
```

The config still has two models, one prompt variant, max_tokens=64,
temperature=0.2 and thinking disabled. Existing references from other action
sets are incompatible; new annotations identify `compact_actions_v2`.
