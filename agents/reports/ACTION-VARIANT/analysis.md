# Change report: ACTION-VARIANT

2026-11-15 · code analyst · base `49e4fb2` · read-only pipeline analysis.

## Result

Save the requested compact action set as a **new, unactivated YAML draft** in
`experiments/actions/`, with a self-contained `text`, nine-field
`response_schema`, example, and an explicit compatibility note. Do not claim that
selecting its ID in the current runner works. No source change is needed to
fulfil the user's artifact request. Preserve baseline, v1, annotations and all
sample data, including the test split.

## Observed implementation

- `src/llm_pipeline/prompting/loaders.py:57–63` requires legacy
  `recommendation`, `scene_interpretation`, and `supporting_object_ids` fields;
  the proposed schema is rejected.
- `src/llm_pipeline/prompting/formatting.py:71–75` unconditionally binds
  `supporting_object_ids.items`; merely relaxing the loader still fails here.
- `src/llm_pipeline/validation.py:12–24` seeds a legacy annotation and
  `:74–76` unconditionally requires the two legacy decision fields in complete
  ground truth. `writer.py:55,69–85` creates that draft during preparation.
- `experiments/system_prompts/semantic_advisor_v1.md` asks for an explanation,
  outstanding checks and a separate adjacent-lane-change interpretation.
  Template `maneuver_alternatives.py` explicitly separates adjacent-lane changes
  from passing; `staged_assessment.py` asks for slowing, lane changes and checks.
  These instructions conflict with an unrestricted claim of nine-field support.
- `experiments/configs/baseline.yaml` selects only the legacy action/system IDs.
- `compare_output()` otherwise validates a provided schema generically and
  displays expected fields, but this does not remove the complete-GT restriction.
- No `llm_pipeline` tests were found in the current tracked file inventory;
  the README's test description is not evidence of actual coverage.

## Proposed contract

| File | Scoped change | Purpose |
|---|---|---|
| New YAML under `experiments/actions/` | Unique ID; inactive draft metadata; codebook; nine required scalar strings; no extra keys; conditional lane rules | Persist the agreed proposal in the requested resource location |
| Existing source/config/data | None | Avoid silently migrating the output/annotation/prompt contract |

The output has `action`, `reason_codes`, `scene`, `ego_lane`,
`reason_code_ego_lane`, `left_ego`, `reason_code_left`, `right_ego`,
`reason_code_right`. Every `UNKNOWN_*` lane/side code requires a paired
`PROBABLY_*` hypothesis. Turn-lane codes are intersection-only. A hypothesis is
an explicit estimate and never changes missing input facts into observed facts.
Multiple accepted reference hypotheses remain outside model output.

## Alternative and scope

A genuinely runnable new contract needs coordinated loader/formatter,
schema-based annotation creation and validation, coherent versioned system/template
pairing, and regression tests for legacy and new contracts. This is a separate
integration change, not a two-line loader relaxation. It is not needed for the
current request to save the action set.

## Appropriate checks

Parse YAML; check the embedded Draft 2020-12 schema; validate the supplied
example. Reject extra/missing fields, arrays/nulls, unsupported action codes,
unknown lane codes without paired hypotheses, incompatible hypothesis roles,
and turn-lane codes outside intersections. Verify baseline/v1 remain unchanged.
These are artifact/contract checks, not measured model performance or evidence
that one real-world action is uniquely correct.

## Execution and limits

Actually inspected the files above using `rg`, `cat`, and line-numbered reads;
checked Git base/status. No model call, sample read/write, production change,
test change, or test-split access was performed by this analyst.
