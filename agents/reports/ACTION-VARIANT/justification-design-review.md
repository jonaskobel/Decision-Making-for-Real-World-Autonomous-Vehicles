# Compact alternative justification: design review

2026-11-17 · independent analysis · training-only existing reports, current v2
contract and pipeline sources. No sample/test data or model weights were opened;
no model was called. This report is the only repository file written by this
analyst for this task.

## Recommendation

Preserve v2 and introduce a runnable v3 with **two additional scalar enum fields**:
`left_option` and `right_option`. They describe the current disposition of each
lateral alternative. Existing `left_ego`/`right_ego` continue to describe topology;
their evidence/hypothesis reasons do not become occupancy or safety claims.

Use a small vocabulary:

| Code | Meaning |
|---|---|
| `CANDIDATE` | Plausible alternative worth planner evaluation; no clearance certification. |
| `ACTOR_CHECK` | Plausible candidate with a reported/visible actor whose interaction needs checking; **not a veto**. |
| `NO_SPACE` | Observed or explicitly hypothesized geometry excludes a plausible lateral path. Missing data alone or an occupied lane is insufficient. |
| `RESTRICTED` | Supported signs, markings or access rules prohibit this alternative. Missing legality is not this code. |
| `ROUTE_CONFLICT` | A known route requirement conflicts with this alternative. A guessed lane movement is not a known ego route. |
| `CONFLICT` | Supported current spatial/temporal conflict excludes this candidate for this decision. Mere proximity or an unassigned rear actor is insufficient. |
| `TRAFFIC_WAIT` | Red signal, priority crossing or ordinary queue requires retaining position instead of bypassing it. |
| `NO_NEED` | Ordinary continuation is selected; no local bypass need is established. |
| `LOWER_PRIORITY` | Another candidate wins the declared annotation tie-break; this alternative is not claimed impossible. |

These are alternative dispositions, not nine new sensed facts. Keep only one
decisive code per side. Do not add `SAFE`, `CLEAR`, `NO_OBJECTS` or an undifferentiated
`UNSAFE` code. They would either overclaim evidence or conceal what the model used.

## Output size and alternatives

Two scalar fields preserve the existing simple output structure. A nested
`justify_action: {left: ..., right: ...}` object is also workable if that name is
preferred; it is not a material token-saving improvement. A single composite code
couples two independent decisions and needs a combinatorial vocabulary.

Measured with the existing local Qwen3.5 tokenizer, compact JSON, special tokens
disabled, only the isolated added fragment:

| Shape | Example | Tokens |
|---|---|---:|
| Two scalars | `{"left_option":"ACTOR_CHECK","right_option":"NO_SPACE"}` | 14 |
| Nested | `{"justify_action":{"left":"ACTOR_CHECK","right":"NO_SPACE"}}` | 15 |
| Composite | `{"justify_action":"LEFT_ACTOR_RIGHT_NO_SPACE"}` | 11 |

These are tokenizer observations for these exact strings, not output-length or
latency measurements of a model run. No tokenizer/weight download was performed.

## Nonoverlapping action meanings

Restore the user's `CONSIDER_LANE_CHANGE_LEFT/RIGHT` in v3, yielding seven actions:
the existing WAIT/STOP/CONTINUE_ROUTE plus lane-change and passing candidates.

- `CONSIDER_LANE_CHANGE_*`: the intended bypass uses an adjacent same-direction
  motor lane. Candidate clearance/legality checks may remain outstanding.
- `CONSIDER_PASSING_*`: the intended bypass does not consist of that adjacent
  same-direction lane change, for example a plausible non-lane or opposing-side
  alternative. Neither class authorizes execution.
- Determine the action family from intended topology, not from how uncertain its
  rear gap is. A same-direction lane change must not become PASSING just because
  safety checks remain unresolved.
- If topology is uncertain, the mandatory existing `PROBABLY_*` label supplies an
  explicit estimate; it does not turn that estimate into a measured lane or route.

## Consistency rules

1. Retain v2's decisive traffic-condition precedence and STOP/WAIT motion
   distinction. Ordinary red/queue/crossing cases use `TRAFFIC_WAIT` for lateral
   alternatives; the root `reason_codes` identifies the particular condition.
2. A selected lateral side must be `CANDIDATE` or `ACTOR_CHECK`. `ACTOR_CHECK` may
   accompany a selected candidate and does not require choosing WAIT.
3. For a local obstruction, a side marked `CANDIDATE` or `ACTOR_CHECK` must not be
   rejected solely because a rear gap is unknown. If one is the only plausible
   side and no stronger stop/hold requirement is supported, select its CONSIDER
   action. If both qualify equivalently, retain a documented LEFT tie-break and
   mark the other `LOWER_PRIORITY`.
4. A STOP/WAIT with a local-obstruction root reason needs actual alternative
   exclusions, such as NO_SPACE/RESTRICTED/ROUTE_CONFLICT/CONFLICT. Merely writing
   `ACTOR_CHECK` is not a completed rejection explanation. This exposes the
   unwanted blanket-WAIT behavior instead of legitimizing it.
5. Enforce basic action/disposition combinations in JSON Schema. Verify claims
   about real markings, conflict, route and ego motion against inputs/reference
   annotations; schema validity alone cannot verify them.
6. Do not blindly equate a topology label with a safety result. A driving lane can
   exist but contain an actor; opposing traffic does not itself make every possible
   passing candidate illegal. For any within-lane passing scope, a curb boundary
   also does not by itself measure remaining usable lane width.

The two side fields explain the two lateral alternatives economically. The root
reason plus explicit motion/priority rules explain continuation versus stopping/
waiting. This is intentionally smaller than one separate reason for every one of
the seven action codes.

## Training scene2.1 / sample 46

Existing training-only evidence is recorded in
[training-a.md](../ACTION-SET-DESIGN/training-a.md#16-scene21),
[lane-review-a.md](../ACTION-SET-DESIGN/lane-review-a.md#structured-evidence-that-changes-the-lane-reading),
and the provisional
[training-label entry](../../../experiments/annotations/training_labels_named_draft.yaml).
They report:

- Same-approach lane immediately left, local blue-light/person activity beside
  the curbside stopped car, and no established ordinary signal-queue cause.
- Ego speed **1.746 m/s**, observed waiting **0 s**. Under the current phase
  definitions, WAIT is not the right code for remaining behind while moving;
  if a stop is warranted, the phase code is STOP.
- O1 CAR at approximately `(forward=-0.82, left=+3.28)` m, speed **9.98 m/s**.
  That is important actor evidence; it contradicts a blanket left-empty claim.
  It does not establish a verified image-to-ID match, target-lane membership,
  bumper gap or timed lane-change conflict.

Accordingly, the earlier candidate-only interpretation is coherent with
`CONSIDER_LANE_CHANGE_LEFT` and `left_option: ACTOR_CHECK`, while preserving the
need to check O1. `right_option: NO_SPACE` is appropriate only if the main agent's
current inspection supports no plausible right bypass. This is a provisional
design example, not a new complete ground-truth label or proof of executability.

Do not turn O1's mere presence into `CONFLICT` or `RESTRICTED` to justify a prior
WAIT answer. Conversely, do not erase O1 to make a desired lane-change answer
appear safe.

## Integration checks

New versioned system/template instructions must stop saying "nine fields" and
must include the lane-change action family and disposition semantics. Preserve
the previous versions' resource IDs, output contracts and saved artifacts.
The schema-driven annotation/writer work already supports additional required
scalar fields; no accepted-hypothesis scoring or dataset migration is needed.

Useful behavior cases: candidate plus ACTOR_CHECK accepted; chosen side with an
exclusion rejected; local STOP/WAIT plus an unvetoed candidate rejected; ordinary
traffic WAIT with TRAFFIC_WAIT accepted; wrong topology/action-family rejected
where the labels establish it; missing/extra fields rejected; all v1/v2 tests
retained. Keep input-dependent conflict checks separate from structural tests.
