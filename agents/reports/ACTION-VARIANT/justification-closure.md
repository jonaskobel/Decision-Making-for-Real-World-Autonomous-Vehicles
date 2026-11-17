# Alternative justifications v3 complete

2026-11-17. Added a runnable versioned variant with eleven scalar output codes:
the nine existing scene fields plus `justify_left` and `justify_right`.

## Result

- New `semantic_maneuvers_v3.yaml`, `semantic_advisor_v3.md`, and
  `experiments/configs/scene_labels_v3.yaml`. All four presentations build.
- Restored distinct adjacent same-direction LANE_CHANGE candidates; PASSING
  represents other driveable side space. Added SHOULDER topology and STOP_CUE
  for an actual stop instruction, which blue lights alone do not establish.
- CANDIDATE and ACTOR_CHECK are selectable alternatives. An unresolved rear
  gap or an unassigned nearby actor is not an established CONFLICT. Local
  WAIT/STOP requires concrete rejected alternatives; side/action/topology
  contradictions fail the schema. Left is the declared tie-break.
- Known or estimated BUS_LANE can be a same-direction candidate if no
  ego-applicable restriction is established; unknown permission is not itself
  a restriction. The model's claims still need reference assessment.
- Existing generic loader, annotations and persistence require no API change.
  Previous versioned assets/configuration and source samples were preserved.
- Added only versioned template support and an opt-in `compact_schema` rendering
  option. V1/v2 retain their existing indented output instructions. README and
  architecture describe setup, codes and limits.

## Training evidence

Inspected only training sample46 (`scene2.1/sample_37fbd455b0f1f905`) camera and
sample JSON. O1 is behind-left at (-0.818,+3.276)m and 9.983m/s, without a confirmed
lane assignment or predicted conflict. Ego is moving at 1.746m/s. The published
LC_LEFT / ACTOR_CHECK / NO_SPACE example is a planner-candidate label proposal,
not a certified safe lane change or a complete ground-truth adjudication. No
test-set data was inspected and no sample files were written.

## Actual validation

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest llm_pipeline.tests.test_action_justification llm_pipeline.tests.test_action_contracts -v
```

Coordinator final run: **23 tests passed**, 1.048 seconds reported by unittest.
This includes 11 new methods with table cases, 12 existing regression methods,
all seven actions, complete eleven-field references, persistence, offline
revalidation, BUS topology and compact-schema equivalence. Independent review
found no remaining actionable findings after the BUS coverage clarification.
`git diff --check` passed. A scoped `git diff --exit-code` for tracked v1 assets,
baseline, samples and existing training labels returned zero with no differences.

Tokenizer-only measurement using the cached Qwen3.5-9B tokenizer snapshot
`938d8919941c6e7efd3c7150eff7fe9d12afa631`, without special tokens: the final v3
schema is 6,007 tokens indented versus 2,735 compact. The codebook is 1,517 tokens.
Only the compact representation is embedded in v3 prompts. These counts are not
an inference-time measurement. No model weights were loaded or inference run.

Schema consistency does not prove correct perception or internal reasoning;
ground-truth comparison is still needed to assess invented exclusions. Alternative
accepted-hypothesis sets and new semantic-quality metrics are outside this change.

Evidence: [plan](justification-plan.md), [design review](justification-design-review.md),
[tests](justification-tests.md), [final review](justification-review.md).
