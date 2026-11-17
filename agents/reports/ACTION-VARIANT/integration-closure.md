# ACTION-VARIANT integration complete

2026-11-15. Fixed the reported `Action set needs an enum for recommendation`
error: the loader required v1-specific fields despite v2 declaring a different
valid response schema. The earlier standalone artifact is now integrated.

The loader validates the selected object schema; optional object references
retain their sample-local restrictions. Annotation drafts and complete-reference
validation use the selected fields, while preserving the v1 two-field minimum.
Existing annotation files are never migrated or overwritten.

`experiments/configs/scene_labels_v2.yaml` pairs the compact action set with
`semantic_advisor_v2` and four compatible presentations. The user's existing
`baseline copy.yaml` received only the matching system/template references.
The builder rejects incompatible combinations. V1 resources and baseline remain
unchanged; new versioned functions handle the two maneuver-oriented v2 templates.

## Validation

- Coordinator reran
  `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest llm_pipeline.tests.test_action_contracts -v`:
  **12 tests passed** (0.347 seconds reported by unittest).
- `git diff --check` passed.
- `git diff --exit-code -- experiments/actions/semantic_maneuvers_v1.yaml experiments/configs/baseline.yaml experiments/system_prompts/semantic_advisor_v1.md samples experiments/annotations/training_labels_named_draft.yaml`
  returned exit code 0 with no differences.
- Independent reviewer passed the tests and a separate synthetic save/reload/
  comparison smoke check. All four v1 renderers produced byte-identical prompt
  text against HEAD for the same synthetic fixture. No remaining findings.

No real sample data was read or written by this integration, and no inference
was performed. Tests exercise synthetic scene data, real prompt building,
persistence, schema validation and offline review. Alternative accepted-hypothesis
sets and semantic-quality metrics remain outside this fix.

Notebook users must reload modules/configuration (or restart the kernel and
rerun setup/loading cells); existing Python objects retain their earlier state.

Evidence: [plan](integration-plan.md),
[implementation](integration-implementation.md), [tests](integration-tests.md),
[review](integration-review.md).
