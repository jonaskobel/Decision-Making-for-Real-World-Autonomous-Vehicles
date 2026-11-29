# Three real scene2.1 prompt examples

Generated on 2026-11-28 from the user's two MCAP files in
`~/Documents/Semesterarbeit/scen2/scen2.1`. No model inference, predicted answer or
ground-truth annotation was generated. Only the front image is attached to the
prepared request; the sample directories also preserve optional side images.

| Example | Scene profile | Prompt | History |
|---|---|---|---|
| [Compact history](compact_history/prompt.txt) | `profile_02` | `compact_history_v1` | two past observations |
| [Balanced current context](balanced_objects/prompt.txt) | `profile_balanced_context` | `compact_context_v1` | none |
| [Structured history](structured_history/prompt.txt) | `profile_balanced_context` | `structured_history_v1` | two past observations |

These three default runs use the same first trigger-confirmed decision time:
`1781682450680247877` ns. All select four actors in this particular snapshot.
Actual history ages are approximately 4.423 s and 2.422 s. The history is measured
past motion, expressed in the current ego frame where the recorded frames permit
that transformation. It is not a sequence of past model outputs.

## Later point that demonstrates the changed selection

At `1781682474680247877` ns (24 s after the first confirmation, on the unchanged
2-s grid), the original selection includes three cars and omits a side pedestrian.
The balanced profile retains the same three cars **and the pedestrian**:

| Example | Selected / observed | Prompt characters | Actual history ages |
|---|---:|---:|---|
| [Compact history, original selection](later/compact_history/prompt.txt) | 3 / 4 | 4,100 | 4.403 s, 2.402 s |
| [Balanced current context](later/balanced_objects/prompt.txt) | 4 / 4 | 3,931 | none |
| [Balanced structured history](later/structured_history/prompt.txt) | 4 / 4 | 4,571 | 4.403 s, 2.402 s |

The object difference illustrates selection behavior, not proof of a correct
maneuver or improved model accuracy. Prompt sizes are characters, not tokens.
All three later requests use the same front-image bytes and action contract.

## Reproduce

From the repository root, in the project's Python environment:

```bash
python runs/scene_run_compact_history.py
python runs/scene_run_balanced_objects.py
python runs/scene_run_structured_history.py
```

To reproduce the later examples, add
`--timestamp-ns 1781682474680247877 --no-plots` to each command. Paths may be
overridden with `--bag /path/to/scen2.1`. Every invocation creates a new preview
directory; an explicit `--output` must not already exist.

`comparison.json` and `later/comparison.json` index the original full outputs.
Each copied example includes the exact prompt, sample-bound response schema,
resolved experiment settings, scene profile and preview metadata. Absolute paths
in the metadata identify this machine's original run; rerun the starter to
generate equivalent artifacts elsewhere. The three examples change different
factors and are not a complete factorial evaluation.
