# Independent review: compact justifications v3

2026-11-17 · scoped review of the new v3 resources, registry/template additions
and optional compact-schema formatting. The existing uncommitted v1/v2 integration
is prior work; it was checked for regressions, not reimplemented.

## Outcome

No remaining actionable findings in the reviewed implementation. Eleven required
scalar codes preserve the nine-field scene description and add `justify_left`
and `justify_right`. They make the disposition of each lateral alternative
explicit without an explanation string or one reason list per action.

## Finding resolved during review

Initially an active BUS_LANE, or an unknown side hypothesized as a bus lane, could
not select either lateral action subtype. The final schema admits these labels
for lane-change candidates. The text now requires a plausible same-direction
path and distinguishes a verified restriction applying to ego from missing
permission data. Passing remains a different topology. Reserved non-driving
TRAM_SPACE/CYCLE_PATH/PARKING semantics are explicit in this version.

## Inspected behavior

- `semantic_maneuvers_v3.yaml`: seven action codes; all eleven fields required;
  no extra keys or non-scalar codes. Unknown side/lane roles still require the
  appropriate single hypothesis. Turn-lane scope remains intersection-only.
- CANDIDATE and ACTOR_CHECK both activate a side. For a local obstruction,
  choosing WAIT/STOP while retaining either active side is rejected. Both sides
  active select LEFT under the stated annotation tie-break; RIGHT requires an
  excluded LEFT side. Known motion still distinguishes WAIT/STOP semantically.
- Lane change versus passing is enforced for the represented selected topology.
  Nearby actors and null rear-gap/conflict data are not documented as conflicts.
  STOP_CUE requires an actual stop instruction and cannot be inferred merely
  from blue light/person activity.
- Root cause, side exclusions and continuation/priority dispositions are
  consistent. NO_PATH_EVIDENCE is restricted to an explicitly uncertain side
  accompanied by its mandatory hypothesis; it does not excuse missing rear-gap
  measurements on an otherwise plausible path.
- `semantic_advisor_v3.md`, `scene_labels_v3.yaml`, registry and staged v3 renderer
  agree on eleven fields and candidate semantics. The maneuver-oriented v3 ID
  reuses the generic renderer, which contains no nine-field restriction. Existing
  v1/v2 resource references retain their meanings.
- The optional `compact_schema: true` path in `output_instructions()` changes
  only JSON whitespace. It does not remove constraints or mutate the schema.
  Unflagged v1/v2 instructions retain the previous pretty representation.
- Schema-driven annotations/writer/save/reload/compare handle all eleven fields
  without adding object-reference or explanation fields. Existing sample labels
  and reference sets are not automatically migrated.

## Actual checks

Ran:

```text
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest llm_pipeline.tests.test_action_contracts llm_pipeline.tests.test_action_justification -v
```

At the first review pass, **22 tests passed**: the existing twelve plus ten new
justification tests. Coverage includes four coherent v3 presentations, required
scalar fields, candidate/rejection logic, topology nonoverlap, forced hypotheses,
traffic precedence, side tie-break and complete saved-run annotation comparison.

After the BUS and compact-format changes, ran a focused independent script:

- Draft 2020-12 metaschema and published example validation passed.
- Nine BUS cases passed: known, UNKNOWN_LANE and UNKNOWN_SPACE representations
  each accept LC_LEFT, reject PASSING_LEFT, and accept a supported RESTRICTED
  rejection without an active alternative.
- V1/v2 schema-instruction strings match the existing pretty formatter exactly.
  V3's compact JSON decodes to the exact same bound schema; action documents
  remain unchanged after formatting.
- `git diff --check` passed.

## Limits

These checks establish output/annotation consistency, not model perception or a
proved safe maneuver. Real conflict, permission, signal relevance and ego motion
must still be checked against observations/reference annotations. No real sample,
test split, image or model weight was opened by this reviewer; only existing
training-only reports were used for the earlier design analysis. No model call
or source-data write occurred. The reviewer wrote this report only.
