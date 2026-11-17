# Existing v3 draft shortened

2026-11-17. Reworked the existing v3 draft after the user's prompt-size feedback.
No new action-set version or output-code contract was introduced.

- `semantic_maneuvers_v3.yaml` is now **27 lines**: short English code grammar,
  essential decision rules and a short JSON output instruction.
- Its unchanged schema moved to
  `experiments/actions/schemas/semantic_maneuvers_v3.schema.json`. The loader
  resolves the local JSON file and snapshots its full contents in provenance
  and PreparedPrompt. The model receives the short `output_instructions` string.
- Existing inline schema resources retain their old rendering behavior.
  V3 still has the same eleven fields, codes and strict validation constraints.
- File references are confined to the action directory; ambiguous schema
  sources and malformed short instructions are rejected early.
- The shorter system prompt retains missing-data, camera-attachment, signal,
  object-identity and planner-candidate semantics. Code rules retain mandatory
  hypotheses, intersections, actor-check versus conflict and alternative priority.

## Measurement

Cached Qwen3.5-9B tokenizer snapshot
`938d8919941c6e7efd3c7150eff7fe9d12afa631`, special tokens disabled. Compared exact
before/after instructions and the same synthetic scene, without loading weights.

| Measured text | Before | After |
|---|---:|---:|
| System + action text + output instruction | 4,792 | 783 |
| Full JSON synthetic prompt | 5,159 | 1,150 |
| Compact facts synthetic prompt | 5,028 | 1,019 |
| Maneuver alternatives synthetic prompt | 5,224 | 1,215 |
| Staged assessment synthetic prompt | 5,284 | 1,275 |

The instruction reduction is 83.66%. The final instruction text is 2,996
characters. Actual sample-dependent facts and image costs vary. This measures
tokens, not generation time or scene-understanding accuracy.

## Verification

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest discover -s src/llm_pipeline/tests -v
```

Coordinator final run: **33 tests passed**, 0.939 seconds reported by unittest.
`git diff --check` passed. Explicitly compared the resolved schema with the
before-change snapshot: exactly equal. All four v3 prompts omit schema markers.
Tests retain semantic cases and cover schema source/path validation, source
mutation/deletion after saving, provenance, persistence and legacy fallbacks.

No real sample data or test-split data was inspected or changed, and no model
inference was run. Prompt shortening has not been evaluated for model accuracy.
Independent review: [shortening-review.md](shortening-review.md).
Tests: [shortening-tests.md](shortening-tests.md).

Continue using `experiments/configs/scene_labels_v3.yaml` after reloading notebook
modules/configuration or restarting its kernel and rerunning setup/loading cells.
