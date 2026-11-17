# Compact alternative justifications (v3)

2026-11-17. The user needs coded reasons for rejecting alternatives, especially
the unexplained WAIT in training sample 46 (`scene2.1`). Preserve the nine v2
fields and add two scalar codes, `justify_left` and `justify_right`. Use a new
versioned, runnable variant, not a silent reinterpretation of saved v2 outputs.

## Contract

Seven actions: the five v2 actions plus `CONSIDER_LANE_CHANGE_LEFT/RIGHT`.
Lane change means an adjacent same-direction lane; passing means another
driveable bypass topology. These remain planner candidates, not execution.

Side codes: CANDIDATE, ACTOR_CHECK, NO_SPACE, BLOCKED, RESTRICTED,
ROUTE_MISMATCH, CONFLICT, PRIORITY, NOT_NEEDED, NO_PATH_EVIDENCE.
CANDIDATE and ACTOR_CHECK both require considering that side for a local
obstruction; neither certifies safety. Missing rear clearance is not a veto.
CONFLICT requires evidence of an exclusion, not proximity alone. Each rejected
side names its concrete blocker. A local-obstruction WAIT/STOP cannot coexist
with either candidate code. Choose left when both sides are candidates.

The schema will reject contradictions between side codes, topology, action and
reason. Measurements and scene understanding still need reference assessment;
schema validity cannot verify invented observations or the ego motion phase.

## Ownership and scope

- Main: new v3 action YAML, v3 system/config, minimal versioned template support,
  registry/README, plan/evidence/closure. Preserve all v1/v2 resources and the
  user's configuration copy. No changes to the generic loader/GT interfaces.
- Test engineer: new `test_action_justification.py` only and its test report.
  Synthetic fixtures; existing 12 regression tests must remain green.
- Independent reviewer: design and finished diff, own reports only.
- Training evidence: inspect only the existing sample46 camera and sample JSON.
  Do not read or change test data; do not relabel or write source samples.

## Evidence from sample46

The training inventory's 46th record is `scene2.1/sample_37fbd455b0f1f905`.
The front image shows a blue roof light and people beside a stopped vehicle;
an adjacent lane is visible before the centre division. Structured observations
report O1 at forward -0.818m, left +3.276m, speed 9.983m/s. Its lane and predicted
conflict are null. Ego speed is 1.746m/s. There is no supported LEFT_CLEAR claim,
no established predicted conflict, and ego is not already stationary. For the
user's strategic planner-candidate target, LC_LEFT with ACTOR_CHECK is a compact
label proposal; it is not a verified safe maneuver or a complete human reference.

## Acceptance

All four v3 presentations build with exactly 11 scalar fields and a coherent
system prompt. Valid candidate and rejected-alternative examples pass; malformed
and contradictory combinations fail. Save/reload/annotation comparison works
with the generic workflow. v1/v2 still work. No inference or model-quality claim.
