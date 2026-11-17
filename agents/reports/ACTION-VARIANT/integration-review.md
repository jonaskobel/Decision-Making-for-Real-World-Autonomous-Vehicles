# Independent review: ACTION-VARIANT integration

2026-11-15 · reviewed against `49e4fb2` and the integration plan.

## Outcome

No actionable findings remain in the reviewed integration. The reported legacy
loader failure is addressed together with the dependent prompt and annotation
contracts; the new action set can be prepared and validated without injecting
legacy fields. Earlier artifact-only compatibility limitations are superseded by
this integration review.

## Inspected scope

- `prompting/loaders.py`: validates an explicit object schema, declared required
  fields and the optional object-reference list. It no longer requires the v1
  decision names. Invalid schemas fail before prompt construction.
- `prompting/formatting.py`: copies the schema and binds sample-local object IDs
  only when the reference field exists; the shared action document stays intact.
- `validation.py` and `writer.py`: derive new annotation fields from the chosen
  schema while retaining v1's two-field minimum and two-argument draft API.
  Existing annotation bytes are preserved, and action-set mismatches remain
  incompatible. Required lists are replaced on a copied schema rather than on
  the prepared contract.
- `builder.py`, registry and both maneuver-oriented template modules: reject
  incompatible v2 system/template combinations explicitly. V2 maneuver renderers
  follow the five-action/nine-code contract; v1 renderers preserve their output.
- V2 action metadata, system prompt, both v2 configurations, README and
  architecture documentation: consistent pairing and scope. The baseline config,
  v1 action/system files and existing sample labels were not changed.
- `tests/test_action_contracts.py`: independently owned tests exercise public
  construction, binding, annotation, persistence and offline validation behavior
  with synthetic facts and temporary directories. No model call is involved.

## Actual verification

1. Ran
   `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest llm_pipeline.tests.test_action_contracts -v`:
   **12 tests passed**. Coverage includes all four v2 and v1 presentations;
   schema/source independence; mandatory hypotheses; invalid output/contract
   rejection; mismatch errors; complete and incomplete v2 references; legacy
   references; artifact save/reload/revalidation; non-overwrite behavior; and
   preservation of existing human annotation bytes.
2. Ran an independent synthetic smoke script: built, saved, reloaded and compared
   all four v2 presentations against a complete nine-field reference; built all
   four v1 presentations with restricted IDs and minimal legacy references;
   confirmed both resource-mismatch errors and input/schema independence. Passed.
3. Compared all four v1 renderer strings with the `HEAD` renderer sources using
   the same synthetic fixture: **byte-identical prompt text** for all four.
   Provenance snapshots naturally include the current implementation sources.
4. `git diff --check` passed at review time.

## Limits and data handling

No real training/test sample was opened or modified by this reviewer. All writes
other than this report occurred under temporary synthetic directories. No weights
were loaded and no model or network inference was performed. These checks establish
construction/validation compatibility, not scene-understanding accuracy. Multiple
acceptable reference hypotheses remain outside the comparison workflow, as the
documentation states.
