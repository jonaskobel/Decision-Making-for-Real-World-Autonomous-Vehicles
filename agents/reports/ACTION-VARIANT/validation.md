# ACTION-VARIANT validation

2026-11-15. Artifact-only implementation; no runner migration.

- Added `experiments/actions/semantic_maneuvers_v2.yaml`: English codebook,
  nine scalar fields, forced role-compatible hypotheses, example and JSON Schema.
- Executed an inline Python check with
  `/opt/miniconda3/envs/dl/bin/python`, PyYAML and `Draft202012Validator`.
  YAML/ID/metadata and both v1/v2 metaschemas passed. All **35 contract cases**
  passed: published example, missing/extra fields, arrays, abstention, missing or
  incompatible hypotheses, known-label evidence, intersection context,
  non-intersection continuation, curb evidence and action/reason combinations.
- `git diff --exit-code -- experiments/actions/semantic_maneuvers_v1.yaml experiments/configs experiments/system_prompts src/llm_pipeline samples experiments/annotations/training_labels_named_draft.yaml`
  returned exit code 0 with no differences.
- Independent review: [review.md](review.md). Resolved the junction-continuation
  definition and shared-movement guesses outside intersections; no remaining
  actionable findings.

These checks validate the saved contract, not model scene understanding. No
sample data was read or written, no inference was run, and the current runner
does not yet accept this new response contract. See [analysis.md](analysis.md).
