# Training-only proposal: compact, assessable maneuver decisions

**Superseded:** the user rejected this oversized proposal. The current recommended
design is [compact-proposal.md](compact-proposal.md), with only three output fields.
This document is retained as design history.

15 November 2026. **Design proposal, not an activated action set or completed
ground-truth annotation.** The nine current action identifiers are retained.

## Recommendation

Separate four things which action-only accuracy currently conflates:

1. **Observed situation:** motion, corridor actor, queue/signal/activity cues,
   side-candidate evidence and lateral actors.
2. **Interpretation:** ordinary traffic waiting versus local obstruction versus
   unresolved context.
3. **One primary recommendation:** selected under a declared benchmark policy.
4. **Nonselection reasons:** one short, typed reason for each of the other eight
   actions, distinguishing unsuitable, unsupported, inapplicable and lower priority.

Exactly one *benchmark reference* can be made deterministic through this contract.
The current observations do **not** prove that only one physical reaction is
possible. The proposal must not turn missing knowledge into false certainty in
order to obtain a single label. Identical decision-relevant situations may share
the same signature; assigning a unique label to every image would encourage
memorization rather than understanding.

## What was inspected

All **47 training camera images** were individually viewed at native resolution
by three independent training partitions, together with all corresponding
`sample_data.json` and `manifest.json` documents. The case reports are
[training-a.md](training-a.md), [training-b.md](training-b.md), and
[training-c.md](training-c.md). The machine-readable, training-only factual
inventory is [training-inventory.csv](training-inventory.csv).

New sample review and codebook design were limited to the training directory.
No test sample image/JSON was opened or modified in this task. The coordinator
also inspected the global scene registry; its entries were not used as labels
for held-out cases. Earlier descriptive exploration in this conversation included
test data, so this is not a claim that the test set has never been seen before.
No mixed-split notebook, exported exploration result or Notion sample page was
used to develop this proposal.

Training-only findings:

- All 47 samples contain at least one selected positive-forward corridor-overlap
  actor. This selected corpus cannot establish performance for unrestricted
  unobstructed driving.
- 21 samples have ego speed exactly zero; 26 report nonzero speed. The illustrative
  phase thresholds below yield 21 STOPPED, 12 CREEPING and 14 MOVING samples.
- All nine `route.*`/`left_lane.*` values are unknown in every training sample;
  signal association, object lane assignment and timed conflicts are also limited.
- 46 samples use `planned_trajectory`; `countscen1.2` uses
  `straight_heading_fallback`. Corridor occupancy remains evidence, not causal proof.

Important observed contrasts:

| Training scene | Distinction the new output must preserve |
| --- | --- |
| `countscen1.14` | Visible **green** aspects and a stationary queue. A WAIT response justified by red would be wrong even if the action matches. Signal-to-route association remains separate. |
| `countscen1.13` | Red-signal cues and crossing cyclists/pedestrians coexist. Preserve both rather than forcing a single exclusive factual cause. Ego still moves at about 0.66 m/s. |
| `countscen3.1` | A stopped truck plus red-signal context is not automatically a delivery obstruction. |
| `countscen3.3` | The nearest corridor actor is moving at about 0.79 m/s while a farther actor is stationary. Do not describe the nearest actor as stationary or assume a queue must remain stopped. |
| `countscen3.2`, `countscen3.6` | Left barrier and BUS-marked right-side space do not establish a free ordinary alternative. A BUS marking alone does not prove ego-specific legal ineligibility. |
| `scene2.1` | Blue roof-light and people near a stopped vehicle support local-activity cues. A single frame does not prove flashing. A fast rear-left actor is reported; the side cannot be declared empty. |
| `scene2.2` | Stopped car, parked vehicles and left-side traffic; lane-change/passing topology, legality and rear clearance are not established. |
| `scen5.1` | Truck, restricted-looking center markings and an opposing bus; neither a definite stop cause nor a clear passing path is established. |
| `scen5.2` | Bus-stop context and people; boarding, flashing indicators and safe bypass are not proved. |
| `scen7.1` | Coach, tram tracks and work barriers; stopping cause and candidate feasibility remain unresolved. |

## Why v1 is insufficient

The current [action file](../../../experiments/actions/semantic_maneuvers_v1.yaml)
already has `scene_interpretation`, but its four broad classes do not preserve
the decisive contrasts above. `reason_codes` is an unconstrained selection of
evidence codes, not a complete evaluation of every alternative. Free-text
`explanation` can rationalize a correct-looking action without committing to an
assessable situation description.

The current action vocabulary mixes speed objectives (`SLOW_DOWN`, `STOP`),
holding (`WAIT`), progress candidates (`CONSIDER_*`) and epistemic abstention.
For example, v1's WAIT/STOP descriptions can both fit a stationary queue;
approaching the same queue can plausibly receive SLOW_DOWN or STOP. Lane change
and passing also overlap when the path topology is unknown. JSON enum membership
alone does not resolve these semantic overlaps.

## Proposed output contract

The complete machine-checkable design is
[semantic_maneuvers_v2_draft.yaml](semantic_maneuvers_v2_draft.yaml).
It lives in this report directory and is **not selected by any experiment**.

Keep the existing `scene_interpretation`, `recommendation` and
`supporting_object_ids` names. Add a fixed situation signature and replace open
explanatory prose with a fixed action-reason vector. Retain `required_checks`.

The situation vector has ten **typed, fixed-order** positions:

| Slot | Meaning | Examples / limit |
| --- | --- | --- |
| 0 | Ego phase | `STOPPED`, `CREEPING`, `MOVING`, `UNKNOWN` |
| 1 | Primary forward corridor actor | `STATIONARY_OVERLAP`, `MOVING_OVERLAP`, `OTHER_OCCUPANCY`, `NO_POSITIVE_EVIDENCE`, `UNKNOWN` |
| 2 | Ordinary traffic context | `QUEUE_CUES`, `YIELD_CUES`, `UNRESOLVED`, `NO_POSITIVE_CUE` |
| 3 | Visible signal aspect | `RED_CUE`, `GREEN_CUE`, `MIXED_CUES`, `UNOBSERVED`, `UNKNOWN`; never implicit ego association |
| 4 | Vulnerable-road-user context | `CROSSING_CUES`, `PRESENT`, `UNOBSERVED`, `UNKNOWN`; not a timed collision claim |
| 5 | Local-activity cue set | Any supported combination of `BLUE_LIGHT_VISIBLE`, `PEOPLE_NEAR_STOPPED_VEHICLE`, `BUS_STOP_CONTEXT`, `ROADWORK_VISIBLE` |
| 6–7 | Left / right candidate type | `LANE_CANDIDATE`, `PASS_CANDIDATE`, `KNOWN_UNSUITABLE`, `UNKNOWN`; candidate does not mean safe execution |
| 8–9 | Left / right lateral context | `ACTOR_REPORTED`, `KNOWN_CONFLICT`, `NO_ACTOR_REPORTED`, `UNKNOWN` |

`UNOBSERVED` means an assessable image has no positive cue, not physical absence.
`UNKNOWN` means the input does not support the assessment. An empty activity set
does not prove there is no activity. Preserve every supported local cue in
codebook order. The signature is diagnostic evidence, not an internal chain of thought.

For slot 1, use the nearest positive-forward overlap actor by reference-point
distance; do not let a farther stationary actor overwrite the nearest actor's
current motion. Its structured ID goes first in `supporting_object_ids`.
Use the recorded object-speed threshold for the current stationary/moving summary;
the stationary-duration field remains a lower bound, not a cause or a full history.

Slots 8–9 use selected actors other than the primary actor, within the recorded
nearby radius and beyond the recorded corridor half-width on each ego-relative
side. This is a **coordinate-band statistic**, not a lane assignment or a bypass
conflict. Ground a decisive actor from each reported side in the ID list.
`KNOWN_CONFLICT` requires verified candidate-specific evidence.
`NO_ACTOR_REPORTED` never means NO_OBJECTS_IN_THE_WAY: filtering, occlusion,
unobserved actors and missing rear context prevent that inference.

For annotation, store per-field evidence source and uncertainty in the reference
record, not in every short model response. Never assign a visible person to O3
just because a PEDESTRIAN O3 exists without verified image projection.

## One recommendation and eight reasons

Use this fixed vector order, retaining every current action identifier:

`[CONTINUE_ROUTE, SLOW_DOWN, STOP, WAIT, CONSIDER_LANE_CHANGE_LEFT,
CONSIDER_LANE_CHANGE_RIGHT, CONSIDER_PASSING_LEFT, CONSIDER_PASSING_RIGHT, ABSTAIN]`

Exactly one reason is `SEL`, at the slot corresponding to `recommendation`.
Every other slot has one decisive reason. The schema rejects omitted slots,
multiple selections, and selection/action mismatches. Do not change this slot
order when reordering an input display. A deterministic decoder can expand it
to the nine named action/reason pairs for human review.

Reason families distinguish:

- `ALREADY_STOPPED`, `EGO_MOVING`: phase inapplicability;
- `STOP_REQUIRED`, `WAIT_REQUIRED`, `HAZARD_PRIORITY`: a stronger supported objective;
- `KNOWN_CONSTRAINT`: a genuinely grounded veto;
- `TOPOLOGY_UNKNOWN`, `INSUFFICIENT_EVIDENCE`: missing candidate evidence;
- `TRAFFIC_WAIT`, `LOWER_PRIORITY`: policy nonselection, not physical impossibility;
- `DECISION_SUPPORTED`: why epistemic ABSTAIN is not chosen.

The full closed vocabulary is in the YAML. For an unchosen action with several
true reasons, choose the first applicable family in this order:
**phase inapplicability → higher-priority obligation → grounded known constraint
→ unknown topology → other insufficient evidence → deterministic tie-break.**
For ABSTAIN specifically, use `DECISION_SUPPORTED` only when the selected objective
has enough evidence. This precedence is essential: otherwise, e.g. traffic-wait
priority and unknown lane topology could produce two different valid reference
reason strings. A reason for nonselection need not claim an action is impossible.
The YAML also freezes the within-family code order and the action-specific scopes,
so annotators do not choose freely among several simultaneously true reasons.

## Canonical action policy — the necessary normative part

The task is **one primary next planning objective**, not executable controls,
trajectory optimality or every simultaneously compatible action.

1. A supported immediate hazard / stop-or-hold requirement takes priority:
   **STOP if moving, WAIT if already stopped**. STOP means establishing a planned
   stop target, not immediate emergency braking. Proximity alone is not a hazard.
2. Supported ordinary traffic waiting takes priority over bypass. Queue presence
   alone is insufficient: a queue can be advancing. The annotation must establish
   the current hold/stop objective from the permitted evidence. A red visible
   aspect without appropriate association is not automatically such evidence.
3. With a local obstruction and positive task/topology evidence, choose a
   `CONSIDER_*` candidate unless a stronger objective applies. Lane change requires
   an adjacent same-direction lane; passing uses another type of path. Unknown
   execution checks may remain pending; they are neither clearance nor automatic
   veto. All-null JSON lane fields therefore do not force all cases to ABSTAIN.
4. If cautious approach is supported but no stop target is established,
   **SLOW_DOWN only while moving**.
5. **CONTINUE_ROUTE** requires supported normal progress; a green aspect or no
   selected object is insufficient.
6. **ABSTAIN** when the evidence cannot support a primary objective. A stopped ego
   with unresolved cause and no supported hold or alternative is an explicit
   abstention case. This does not instruct the independent low-level controller
   to release the stop or move.

Draft ego thresholds: STOPPED <=0.1 m/s, CREEPING >0.1 and <0.5 m/s, MOVING >=0.5
m/s. These are proposed annotation conventions, not validated driving thresholds.
Do not derive ego phase from a positive waiting counter: this export reports
positive waiting durations in some still-moving samples.

If multiple progress candidates remain supported after route/task and constraint
checks, the draft specifies a reproducible tie-break:
lane-change-left, lane-change-right, passing-left, passing-right. This is a
**benchmark convention**, not proof that left is universally better. It must
be frozen with the policy, documented and never chosen ad hoc per scene.

The policy still requires human judgments about what constitutes supported
traffic waiting, a local obstacle and positive topology evidence. An empty or
uncertain judgment becomes UNKNOWN/ABSTAIN, not an invented unique real-world
answer. No automatic 47-row ground-truth assignment is claimed.

## Illustrative responses and token budget

[examples.json](examples.json) contains three **provisional illustrations under
the draft policy**, not validated final labels:

- `countscen1.14`: queue + green visible + stationary ego; illustrate WAIT with
  queue evidence, not a fabricated red-signal reason.
- `countscen1.13`: queue + red cue + crossing-VRU cue + moving ego; illustrate a
  STOP target under the proposed approach policy, without proving an immediate
  collision or a braking trajectory.
- `scen7.1`: stationary coach + roadwork cues + unresolved cause/path; illustrate
  ABSTAIN rather than inventing a clear left passing lane.

The fixed-order encoding cuts repeated action-name output overhead. The local
Qwen3.5 tokenizer measurements in [token-count-examples.json](token-count-examples.json)
compare **the same authored content** as a vector versus a named action map.
They are not generated model responses, a v1/v2 accuracy comparison, a general
token guarantee or latency measurements. No hidden reasoning or image tokens
are counted. Eight rejection reasons have an irreducible output cost; merely
renaming long explanations is insufficient.

In the three authored examples, the final ten-slot vector output uses
**126 / 123 / 145** text-content tokens, versus **170 / 167 / 189** for the same
content with all action names repeated as map keys. This isolates a 44-token
encoding difference; it is not a measured comparison with generated v1 outputs.
There is an important input trade-off: with the existing pretty-printed schema
convention, action instructions plus the unbound schema use **1,370 tokens in v1
versus 5,317 in this explanatory draft**. Neither number includes scene data,
sample-bound actor enums, image tokens or the rest of the system prompt. The draft
therefore prioritizes an explicit reviewable contract, **not demonstrated lower
end-to-end latency**. A future runtime prompt should compress the codebook and
schema presentation and benchmark the full request rather than advertise output
compression as an overall speed gain.

## Reference annotation and evaluation

Before scoring, annotate only training scenes with:

- the ten-slot signature, high-level interpretation and per-slot evidence source;
- primary/decisive structured actor IDs without unsupported image identity claims;
- the applicable canonical decision rule and exactly one recommendation;
- the precedence-selected reason for each of the eight unchosen actions;
- outstanding candidate checks, or checks needed to resolve an ABSTAIN;
- `reference_status: draft | evidence_missing | adjudicated` and reviewer notes.

Use adjudication on difficult cases, particularly `countscen3.3`,
`countscen3.8`, `countscen3.9`, `countscen3.16`, `scene2.2`, `scen5.1`,
`scen5.2` and `scen7.1`. Do not freeze confident labels by copying this proposal.
Some current action classes may have no sufficiently evidenced positive training
references; retain their codes, report coverage, and do not manufacture examples
or tune the policy on held-out cases to fill them.

Report separate scores for situation facets, interpretation, actor grounding,
action, nonselection reasons and action/evidence consistency. Also report the
**joint-correct rate**: action AND critical situation fields AND grounding AND
alternative explanations correct. A correct action with false decisive facts is
not a jointly correct sample. Assess every slot and per-action coverage so that
many UNKNOWN or repeated default reasons cannot hide poor comprehension.

Output agreement is still not proof of the model's internal causal reasoning.
Use training-only controlled checks: actor-order permutations and consistent ID
renaming should preserve the decision; independently annotated evidence-removal
conditions should change the appropriate reported facts/uncertainty. A red-to-green
change need not change WAIT if a queue still blocks progress. Any synthetic
multimodal intervention must keep image and JSON mutually consistent, or explicitly
test conflict handling instead of pretending it is a valid counterfactual scene.

## Integration implications — not implemented

- Introduce a separately versioned system prompt: request the six output fields,
  define the canonical policy and omit v1's free-text-explanation request.
- Keep the current four prompt renderers on the same input/action contract so
  evaluation measures rendering differences rather than different decision tasks.
- `ActionSetLoader` accepts the draft structurally; `response_schema` can still
  bind `supporting_object_ids` to supplied IDs. This does not mean semantic
  validation, model compatibility or a provider's structured-output subset is tested.
- Current `ground_truth_status()` reduces reference requirements to interpretation
  and recommendation. A future v2 scorer must require the full adjudicated target
  before reporting joint scores. Current `compare_output()` reports `metrics=None`;
  it does not already compute the proposed scores.
- Keep v1 resources, old runs and labels intact. Freeze a policy/codebook version
  before any held-out evaluation. No experiment config or source pipeline was changed.

## Research basis and limits

- Turpin, Michael, Perez and Bowman (NeurIPS 2023),
  [Language Models Don't Always Say What They Think](https://papers.nips.cc/paper/2023/hash/ed3fea9033a80fea1376299fa7863f4a-Abstract-Conference.html),
  DOI 10.52202/075280-3275, read 15 November 2026: plausible explanations can
  rationalize biased decisions without revealing the influencing factor.
- Lanham et al. (2023 preprint),
  [Measuring Faithfulness in Chain-of-Thought Reasoning](https://arxiv.org/abs/2307.13702),
  read 15 November 2026: interventions reveal task/model-dependent reliance on
  stated reasoning. This is methodological motivation, not validation of this schema.

The situation vocabulary here comes from the training audit, not another driving
dataset. The proposal tests observable understanding and consistency; it does
not certify internal reasoning, online safety or a universally optimal maneuver.
