# ACTION-VARIANT: contract integration implementation

2026-11-15. Implementer scope: four production files only, per
[integration-plan.md](integration-plan.md).

## Implemented

- `src/llm_pipeline/prompting/loaders.py`: loads the action set's own nonempty
  required object schema instead of demanding v1 decision fields. Missing,
  malformed and inconsistent contracts raise contextual `ValueError`s. When
  `supporting_object_ids` is declared, it must retain its array contract.
- `prompting/formatting.py`: binds sample-local reference IDs only if that field
  exists. V2 receives no injected legacy field; source schemas remain untouched.
- `validation.py`: `annotation_draft(sample_id, action_set,
  response_schema=None)` uses the selected schema's required fields. Existing
  two-argument callers and v1 schemas preserve the two decision-field minimum.
  Complete v2 annotations retain all nine required fields and conditional rules.
- `writer.py`: preparation passes the prompt schema into the optional fourth
  `prepare_annotation(..., response_schema=None)` argument. Existing manual
  annotations are still copied verbatim and never overwritten or migrated.

No deviations from the assigned interfaces. No tests/configs/other production
files edited by this implementer. The coordinator handles resource pairing and
prompt templates; independent tests and review are separate workstreams.

## Actual checks

Executed an inline script with
`PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python - <<'PY'` using PyYAML and
`Draft202012Validator`; all checks passed:

- Both real versioned YAML resources load; the v2 example validates.
- V1 accepts a selected `O1`, rejects another ID and rejects a nonempty reference
  list for an empty selection. Empty lists remain valid; original data is intact.
- V2 receives the unmodified nine-field schema without `supporting_object_ids`.
- V1 two-field complete references and v2 nine-field complete references validate;
  a v2 reference missing `reason_code_ego_lane` is invalid.
- Optional-schema draft APIs preserve the previous default and create nine fields
  for v2. Temporary writer checks prove an existing annotation remains byte-for-
  byte intact and is copied unchanged even when another action set is requested.
- Missing/non-object/empty schemas, undeclared required fields, malformed property
  types and a string-valued `supporting_object_ids` all fail with `ValueError`.

Only temporary synthetic annotation output was written. No real sample data,
test split, model weights or inference was used. These focused implementation
checks do not replace the independent integration tests or final review.
