# Compact action-only experiment

This opt-in experiment combines `minimal_facts_v1`, `compact_advisor_v1` and
`compact_actions_v1`. Its sole answer field is `action`; the seven maneuver
codes match v3. It adds no scene/reason/justification labels. The JSON object
keeps the existing output validator and repeat runner compatible.

- [prompt.txt](prompt.txt): complete model text for one training example.
- [sample_data.txt](sample_data.txt): its sparse scene/object description.
- [compact_data.json](compact_data.json): the same short fields as JSON.
- [measurements.json](measurements.json): per-sample counts and tokenizer IDs.
- [Experiment config](../../configs/compact_actions_v1.yaml).
- [Action set](../../actions/compact_actions_v1.yaml).
- [System prompt](../../system_prompts/compact_advisor_v1.md).

The example is `countscen1.14/sample_09bd7c79caa54d44`, with 17 relevant
objects (the training median). It is a presentation of the original
`samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/`
export. These preview files do not replace the canonical SampleData schema and
are not SampleLoader inputs. Source exports and annotations remain unchanged.

## Reading the short facts

Units are metres, seconds and metres/second. Missing dictionary fields mean
unknown. Known false and zero values remain. Null entries inside positional
arrays remain placeholders, preserving column positions. `objects=[]` means no
selected objects, not a certified clear road.

| Short fields | Source meaning |
|---|---|
| `ego v,gear,wait,wait_lb,blockers` | Ego speed/gear, observed waiting duration, lower-bound flag and selected blocker IDs. |
| `route dir,lanes,same_dir_lanes,left_available` | Available direction, total lanes, same-direction lane count and left-lane availability. |
| `left same_dir,legal,clear_to_stopline,rear_safe,conflict` | Existing adjacent left-lane facts, without inferred permissions. |
| `signal state,stopline,ref,obs,ego` | Measured state/stop-line distance, separately named planner-reference distance, raw observations and ego association. |
| `intersection present,d,planner_geometry` | Known presence/distance and availability of planner geometry. |
| `context corridor,horizon,map,geometry,uncertain_excluded` | Corridor source, prediction horizon, map/geometry availability and excluded uncertain count. |
| `camera attached,age` | Actual prompt image attachment and source image age. |
| Object `id,class,f,l,d,lane` | Unchanged ID, class, signed forward/left coordinates, fallback XY distance and known lane. |
| Object `v,vx` | Speed magnitude and signed ground velocity along ego heading; `vx` is not relative closing speed. |
| Object `stop,stop_lb,block,conflict,cues` | Observed stationary duration/bound, corridor overlap, available conflict result and nonempty activity cues. |

True duration bounds with a known duration become `stop>=5` / `wait>=5` in
text. False bound flags remain explicit; a flag with an unknown duration remains
separate. Numbers use three significant digits, including small nonzero speeds.
Exact numbers remain in the source and normal run snapshots.

Repeated relevance reasons/status, constant definitions, absolute timestamps,
topics, schema versions and planner world pose/orientation are omitted. Distance
is redundant when both planar coordinates are available, so it is retained only
as a fallback. The nearest-blocker scalar duplicates the blocker list; empty
activity cues do not establish absence and are omitted. None of these formatting
choices infers a lane, scene type, signal color or stop cause.

## Measured text size

2026-11-19; all 47 training samples, 859 relevant objects. Tokenizers loaded
directly from the existing local Qwen/Gemma `tokenizer.json` caches; no weights
or generation. Counts use `encode(add_special_tokens=False)` on exact complete
prompt text, excluding image tokens and model chat wrappers.

| Tokenizer | Median v3 compact facts | Median new prompt | Total-token reduction vs v3 compact facts |
|---|---:|---:|---:|
| Qwen3.5-9B | 5,349 | 991 | 81.48% |
| Gemma-4-12B | 5,735 | 1,026 | 82.12% |

Reduction against v3 full JSON is 84.64% / 84.87%, respectively. Percentages
compare totals over the same samples, rather than ratios of the displayed
medians. These are text-size measurements, not observed inference-time or
accuracy improvements. Images still contribute processing and input tokens.

The config runs one variant instead of v3's four, on the same two model IDs,
with temperature 0.2, thinking disabled and a 64-token answer limit. Existing
v2/v3 ground truth has a different contract and is reported as incompatible;
separate action-only references are required for accuracy scoring.

## Use

From the repository root, after inspecting the preview:

```bash
python runs/run_001.py \
  --sample samples/samples_profile_mvp/training \
  --models compact_actions_v1 \
  --n-runs 5
```

This command is supplied for the next model experiment; it was not executed
when creating the resources, previews and measurements.
