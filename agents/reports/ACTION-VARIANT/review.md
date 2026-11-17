# Review: ACTION-VARIANT

2026-11-15 · independent code analyst · artifact-only review of
`experiments/actions/semantic_maneuvers_v2.yaml` against the current user request.
No production, test, annotation or sample changes were made by the reviewer.

## Findings and follow-up

**P2 — Align the within-intersection lane definition.** The text defines
`INTERSECTION` as an approach **or within the intersection**, but describes
`TURN_LANE_*` and `UNKNOWN_TURN_LANE` only as approach-lane roles. The ego-lane
conditional requires one of those codes whenever the scene is `INTERSECTION`;
`DRIVING_LANE` and `UNKNOWN_LANE` are explicitly outside-intersection roles.
Consequently, an ego already inside the junction has no role matching the literal
definitions. The follow-up now explicitly states that both turn-lane roles also
describe the corresponding lane's continuation through the junction. **Resolved
by textual inspection.** No new output field is needed.

**P2 — Keep shared-movement guesses intersection-only.** `UNKNOWN_LANE` for ego
is explicitly outside intersections, but originally accepted
`PROBABLY_STRAIGHT_LEFT` and `PROBABLY_STRAIGHT_RIGHT`, which the text defines as
shared movement lanes. Restrict its continuation guesses to
`PROBABLY_STRAIGHT`, `PROBABLY_LEFT`, and `PROBABLY_RIGHT`; keep the combined
guesses for `UNKNOWN_TURN_LANE`.
The follow-up adds this restriction and explains non-intersection bends versus
shared intersection movements. **Resolved by schema recheck and text inspection.**

No remaining actionable findings in the reviewed artifact.

## Checked and accepted

- Exactly nine required scalar string fields; extra keys, arrays and nulls fail.
- Exactly the five requested actions; `ABSTAIN` is absent.
- Every available `UNKNOWN_*` value requires a role-compatible `PROBABLY_*`
  hypothesis; established labels require evidence. CURB/NO_ROAD require NO_ROAD.
- Turn-lane codes require INTERSECTION. Ordinary lane-role codes are restricted
  to non-intersection scenes consistently with their stated definitions.
- STOP versus WAIT depends on ego motion; action/reason pairs prevent progress
  reasons on STOP/WAIT and ordinary traffic waiting as a bypass reason.
- Red/crossing/queue precedence, left-side tie-break and decisive-reason ordering
  make the annotation convention explicit without claiming physical safety.
- The example matches the embedded schema. Compatibility metadata explicitly says
  the current runner is incompatible and requires migration; baseline activation
  is not claimed. Multiple acceptable human hypotheses remain outside output.

## Actual validation

Ran `/opt/miniconda3/envs/dl/bin/python` with PyYAML and
`jsonschema.Draft202012Validator`: schema metaschema check, example validation,
and 16 independent positive/negative checks passed. Cases covered established
versus guessed lane evidence, role-incompatible guesses, progress/stop/bypass
reason combinations, non-intersection ordinary lanes, turn-lane scope, missing
and extra keys, arrays/nulls, and ABSTAIN.

After the two fixes, reran the schema/example checks and seven focused cases:
all three simple ego continuation guesses are accepted outside intersections;
both combined guesses are rejected there and remain accepted for
`UNKNOWN_TURN_LANE`. Checked the junction-continuation wording and explicit
`runner_compatible: false` flag. All passed.

This review establishes artifact consistency within the stated scope, not model
accuracy, unique ground truth for ambiguous observations, or runner compatibility.
