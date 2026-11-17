# V3 alternative-justification tests

2026-11-17 · independent test engineer.

Owned changes: new `src/llm_pipeline/tests/test_action_justification.py` and this
report. Existing tests, source, configurations, annotations and sample data were
not edited by this agent.

## Executed check

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest llm_pipeline.tests.test_action_justification llm_pipeline.tests.test_action_contracts -v
```

Latest result after the BUS-topology and schema-compaction follow-up:
**23 tests passed** (11 new v3 tests and all 12 existing v1/v2 regression
tests); unittest reported 1.312 seconds, exit code 0. Methods include additional
positive/negative table-driven cases.

## V3 behavior checked

- All four configured presentations build with exactly eleven required fields;
  list-valued codes and extra explanatory fields are rejected. Source facts stay
  unchanged and the published example validates.
- A candidate with `ACTOR_CHECK` is valid in synthetic context containing an
  actor behind/left, unknown rear gap and unknown predicted conflict. Replacing
  that recommendation with WAIT/STOP while retaining either active side code is
  invalid. These conditions do not establish a conflict or safe execution.
- WAIT/STOP for a local obstruction accept concrete side exclusions and reject
  PRIORITY/NOT_NEEDED as substitutes. Known driving lanes cannot be NO_SPACE or
  NO_PATH_EVIDENCE; CURB/NO_ROAD require NO_SPACE unless continuing.
- Only-right-active labels select the right action. Both-active labels select
  left for all four CANDIDATE/ACTOR_CHECK combinations.
- Lane-change versus passing is checked for known and guessed side topology:
  adjacent driving lane, unknown lane/space guessed as driving or opposing,
  intersection turn lane, opposing lane, shoulder and guessed shoulder. The
  same topology with the wrong action family fails. All seven action codes have
  positive coverage.
- Known BUS_LANE and UNKNOWN_LANE/UNKNOWN_SPACE guessed as PROBABLY_BUS_LANE
  accept lane-change candidates and reject passing labels. A BUS_LANE excluded
  by an established restriction can instead use RESTRICTED with WAIT. Schema
  checks do not establish lane direction or legal permission; missing permission
  data alone is not treated as a veto.
- The compact schema embedded in every v3 presentation parses back to the exact
  prepared response schema and uses fewer characters than its indented form.
  V1/v2 output instructions retain their exact original indented formatting.
- CONTINUE_ROUTE requires NOT_NEEDED on both sides. RED_CUE, CROSSING, QUEUE and
  STOP_CUE support priority WAIT/STOP and reject bypass candidates. Incompatible
  known-boundary explanations and unknown-lane hypotheses are rejected.
- Generic preparation creates eleven blank reference fields. Exact prompts,
  schemas and provenance survive save/reload; a manual synthetic reference
  compares all eleven fields. Omitting a justification invalidates completeness.
  Saved results can be revalidated and reviewed offline; the original run's
  draft remains frozen and manual reference text is absent from model prompts.

## Limits

Fixtures consist of constructed `SampleData`/`LoadedSample` objects and a
generated 2×2 JPEG in temporary directories. No real training/test data was read
or modified and no model was loaded or called. Passing these checks establishes
the coded contract and workflow, not correct perception, supported exclusion
facts, actual rear safety, unique human labels for ambiguous observations or
model prediction quality. Ego-motion-dependent STOP versus WAIT remains an input
assessment rather than a JSON-only check.
