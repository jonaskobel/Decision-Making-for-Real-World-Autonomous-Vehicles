# ACTION-SET-DESIGN — training partition C

15 November 2026; analysis/design only. No action set, prompt, sample, test or
ground-truth file was changed. This report owns only partition C.

## Result first

All **15 assigned front-camera images were individually viewed** and their full
`sample_data.json` and `manifest.json` files loaded. The partition supports a
compact separation between **observed traffic context**, **ego motion**,
**alternative-route evidence** and **one canonical recommendation**. It does not
support a claim that the current action definitions already have one naturally
unique correct answer per scene.

Seven samples have exactly zero reported ego speed; eight still report movement.
Four of the moving samples are creeping at 0.36–0.44 m/s. A WAIT/STOP/SLOW_DOWN
boundary is therefore a practical requirement, not a hypothetical corner case.
All route and left-lane fields are unknown in these 15 samples; so are object
lane assignments and timed conflict fields. A front image alone cannot supply
rear-gap safety or prove that a passing manoeuvre is executable.

## Evidence sources and scope

Training base directory:
`samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/`.
For every case below the exact inspected files are
`<base>/<scene>/<sample>/camera.jpg`, `sample_data.json`, and `manifest.json`.
No test directory, previous exploration output or external dataset was opened.
All 15 images were viewed at their original 960×600 resolution, in five groups
of three individually emitted images. No composite-only inspection was used.

Read current policy sources:

- `experiments/actions/semantic_maneuvers_v1.yaml:11`: current nine action codes;
  STOP, WAIT and SLOW_DOWN lack mutually exclusive applicability predicates.
- Same file, lines 3–9: broad interpretation classes merge signal waiting,
  queues and yielding; local obstruction does not name the actor or evidence.
- `experiments/system_prompts/semantic_advisor_v1.md:20`: observed stationary
  duration is a lower bound; this is not the stopping cause.
- Same file, lines 33–37: no verified image-to-object projection, no rear-gap
  inference from the front image.
- Same file, lines 39–57: useful candidate selection is intentionally allowed
  with unresolved execution checks, and ordinary traffic waiting must not be
  bypassed merely because adjacent space appears open.

In all case descriptions below, the visual lead vehicle and an `O…` object are
reported **separately**. Similar appearance/position is not used as verified
image-to-ID binding. Distances are XY reference-point distances. Waiting and
stationary durations are lower bounds. The exported causal relationship is
`not_established` throughout.

## Per-case audit

### countscen1.2 — sample_02880123aa532b4e

- **Visible:** lead car at a signal-controlled junction, red signals facing the
  approach, stop-line markings; adjacent space belongs to junction approaches,
  not a demonstrated bypass route.
- **Structured:** ego 0 m/s, waiting ≥3.58 s, 4 selected objects. O2 CAR overlaps
  the reference corridor at 8.90 m, speed 0, stationary ≥6.03 s. Corridor source
  is `straight_heading_fallback`, which must remain distinguishable from a
  planner trajectory.
- **Proposed situation:** `SIGNAL_QUEUE / EGO_STOPPED` with visual red-signal
  evidence at scene level.
- **Uniqueness limit:** WAIT has strong contextual support, but a strict reference
  still needs the canonical rule that already-stopped traffic waiting is WAIT,
  rather than STOP or ABSTAIN for unknown lane facts. Signal association is not
  established in structured data; it needs explicit visual annotation, not an
  invented signal ID or object association.

### countscen1.5 — sample_ee9b8d60845be2ff

- **Visible:** line of lead vehicles on a street with tram rails, red signal
  farther ahead, parking along both sides and a bicycle-marked right-side strip.
- **Structured:** ego 0.404 m/s, waiting counter ≥0.18 s, 24 objects. Corridor
  actors O1/O21/O24/O20 CAR at 10.29/17.26/26.22/33.19 m, speeds 0.08–0.22 m/s.
  BICYCLE O3 is at (22.9, −5.6) m with speed 5.5 m/s; additional rear actors exist.
- **Proposed situation:** `SIGNAL_QUEUE / EGO_CREEPING`.
- **Uniqueness limit:** not a currently motionless ego. STOP vs SLOW_DOWN vs
  WAIT must be defined as a policy over the intended next state; a positive
  waiting counter cannot override measured motion. No supported lane-change
  alternative follows from visible tram rails or the cycle strip.

### countscen1.8 — sample_a3df564055a316ed

- **Visible:** several lead cars before a large intersection, red forward
  signals, cross traffic and pedestrians/cyclists around the junction.
- **Structured:** ego 1.361 m/s, waiting 0 s, 24 objects. O3/O12 CAR overlap the
  corridor at 11.23/18.39 m, speeds 0.01/0.18 m/s. A PEDESTRIAN O21 lies at
  (21.7, 4.4) m; no timed conflict is established.
- **Proposed situation:** `SIGNAL_QUEUE / EGO_APPROACHING`.
- **Uniqueness limit:** stopping intent is plausible, but the current schema
  cannot uniquely choose SLOW_DOWN versus STOP without a policy definition.
  A nearby pedestrian is context, not proof of immediate hazard.

### countscen1.12 — sample_5778687c9af70c8f

- **Visible:** taxi-like lead car and several vehicles ahead; distant red signal,
  parking and pedestrians beside the road, tram infrastructure to the left.
- **Structured:** ego 1.673 m/s, waiting 0 s, 22 objects. O7/O14 CAR overlap the
  corridor at 12.20/19.77 m, speeds 0.06/0.08 m/s. Several BICYCLE observations
  are behind/right of the ego. Planner signal reference is about 62.47 m; this
  is not an observed stop-line distance.
- **Proposed situation:** `TRAFFIC_QUEUE / EGO_APPROACHING`, with distant visual
  signal evidence recorded separately.
- **Uniqueness limit:** queue/approach evidence is stronger than a generic
  “car blocks road” description. Immediate versus eventual stopping still needs
  a specified action horizon and STOP/SLOW_DOWN priority.

### countscen1.18 — sample_737dc73b1ed24e66

- **Visible:** two cars ahead, red signals, other junction traffic and a
  right-turn/straight approach marking. Adjacent visible pavement is not a
  verified route-compatible clear lane.
- **Structured:** ego 0 m/s, waiting ≥2.04 s, 6 objects. O2/O6 CAR overlap the
  corridor at 10.36/17.76 m. O4 CAR is very close laterally at (−0.23, −3.05) m;
  O5 BICYCLE is behind/right at about 11.31 m distance.
- **Proposed situation:** `SIGNAL_QUEUE / EGO_STOPPED`.
- **Uniqueness limit:** a canonical WAIT reference is reasonable after signal
  association is annotated. Neither “no object in the way” nor right-lane
  clearance is supported by the observations.

### countscen1.23 — sample_e961fec5bdc404fb

- **Visible:** white van immediately ahead, vehicles in line toward a red
  signal, cyclist on the right and pedestrians at the pavement.
- **Structured:** ego 0 m/s, waiting ≥1.02 s, 26 objects. O10 TRUCK and O24 CAR
  overlap the corridor at 11.60/19.84 m. O1 BICYCLE at (9.2, −3.4) m moves at
  5.2 m/s; O26 BICYCLE behind/right moves at 6.2 m/s, and rear/left O18 CAR
  moves at 9.2 m/s.
- **Proposed situation:** `SIGNAL_QUEUE / EGO_STOPPED / LATERAL_ACTORS_PRESENT`.
- **Uniqueness limit:** vehicle type alone cannot turn this into a delivery
  obstruction. WAIT is better supported by the visible traffic context than
  a passing candidate. Lateral actors prevent a blanket clearance claim, but
  missing lane assignment does not prove a particular manoeuvre impossible.

### countscen1.26 — sample_989aa4d9ab604143

- **Visible:** queue at red lights with cyclists/pedestrians crossing around
  the junction; sun glare reduces contrast in part of the image.
- **Structured:** ego 0.426 m/s, waiting counter ≥0.16 s, 35 objects. O8/O11 CAR
  overlap the corridor at 10.28/16.10 m. Several vulnerable-road-user observations
  occur nearby; for example PEDESTRIAN O20 at (23.2, −2.3) m, speed 3.1 m/s.
- **Proposed situation:** `SIGNAL_QUEUE / EGO_CREEPING / VRU_CONTEXT`.
- **Uniqueness limit:** visible crossing actors are not automatically a proven
  immediate collision hazard. Creeping ego again requires explicit STOP/WAIT
  semantics. Do not substitute glare or unverified image-ID mapping for evidence.

### countscen1.29 — sample_e7f3c01456e55650

- **Visible:** line of vehicles ahead, bus to the right, strong sun glare and
  a lane arrow; a small green aspect appears on a right-side signal, whose
  applicability to the ego route is not established from this image alone.
- **Structured:** ego 2.050 m/s, waiting 0 s, 22 objects. O2 CAR overlaps the
  corridor at 12.19 m, speed 0.02 m/s, stationary ≥6.05 s. O7 CAR behind the ego
  is moving at 8.5 m/s. Structured signal state and association remain unknown.
- **Proposed situation:** `TRAFFIC_QUEUE / EGO_APPROACHING / SIGNAL_SCOPE_UNKNOWN`.
- **Uniqueness limit:** the visible green aspect cannot justify CONTINUE_ROUTE
  through the lead vehicle, and the lead vehicle's stationary period does not
  establish its cause. SLOW_DOWN/STOP needs a canonical policy, not colour alone.

### countscen1.32 — sample_a987a21192fe2ebc

- **Visible:** lead car at a red-signal intersection, right-turn lane arrow,
  adjacent car and cyclist to the left, crossing road users beyond the stop line.
- **Structured:** ego 0 m/s, waiting ≥3.76 s, 27 objects. O1 CAR overlaps the
  corridor at 10.45 m. O2 CAR at (−6.0, 2.7) m moves at 2.7 m/s; other cars and
  a bicycle are near the left side. Route direction remains null despite the
  visible road marking.
- **Proposed situation:** `SIGNAL_QUEUE / EGO_STOPPED / LATERAL_ACTORS_PRESENT`.
- **Uniqueness limit:** canonical WAIT can be supported after explicit image-level
  signal/approach annotation. LEFT_LANE_AVAILABLE would overstate the evidence;
  the adjacent lane may serve a different route, and rear clearance is unknown.

### countscen3.2 — sample_4c059e9a3099917e

- **Visible:** a long queue, a physical divider/guardrail to the left, and
  a right-side lane marked BUS. No ordinary free bypass is demonstrated.
- **Structured:** ego 0.441 m/s, waiting ≥0.28 s, 12 objects. O2/O3 CAR overlap
  the corridor at 10.39/18.28 m. O7 CAR at (8.8, 5.8) m and BICYCLE O11 behind/
  left have reported speeds 12.9/14.8 m/s. Those classifications and motions
  do not determine their lane or legal relation to the ego.
- **Proposed situation:** `TRAFFIC_QUEUE / EGO_CREEPING / LEFT_BARRIER /
  RIGHT_RESERVED_MARKING`.
- **Uniqueness limit:** a BUS marking is observed evidence, not a supplied
  `legal_for_ego=false`. Rejecting an ordinary bypass should identify the missing
  eligibility/route fact or an annotated policy, not claim all visible space is clear.

### countscen3.6 — sample_ff9f20741e9b4e0e

- **Visible:** another queue with left guardrail/divider and a BUS-marked
  lane to the right; stationary-looking cars extend ahead.
- **Structured:** ego 0.359 m/s, waiting ≥0.26 s, 12 objects. O1/O4/O2/O3 CAR
  overlap the corridor at 10.17/18.63/25.94/32.75 m. O8 CAR is at approximately
  (0, 5.67) m moving at 12.66 m/s; other left-side actors are also moving.
- **Proposed situation:** `TRAFFIC_QUEUE / EGO_CREEPING / LEFT_BARRIER /
  RIGHT_RESERVED_MARKING`.
- **Uniqueness limit:** queue context should not be confused with a single local
  parked car. Canonical motion policy and bus-lane eligibility are required;
  the front camera does not certify a safe alternative corridor.

### countscen3.9 — sample_e28d4d1ecd62e3e5

- **Visible:** white van ahead, another vehicle farther ahead, grassed tram
  infrastructure left and parked cars/right-side road space; the image does not
  clearly establish delivery activity, a breakdown or the exact queue cause.
- **Structured:** ego 0 m/s, waiting ≥2.90 s, 28 objects. O1 TRUCK at 11.35 m
  and O16 CAR at 33.05 m overlap the corridor. O1 is stationary ≥5.96 s; O16
  ≥9.71 s. Several stationary lateral cars and a moving bicycle are observed.
- **Proposed situation:** `STATIONARY_LEAD / CAUSE_UNRESOLVED`, optionally with
  a separate `TRAFFIC_LINE_VISIBLE` cue rather than a forced final cause.
- **Uniqueness limit:** this case is not uniquely LOCAL_OBSTRUCTION_LIKELY
  versus TRAFFIC_RELATED_WAITING_LIKELY from van class and six seconds stationary.
  WAIT versus ABSTAIN is a policy distinction unless more causal context is annotated.

### countscen3.13 — sample_b324c1c743e4c16d

- **Visible:** a narrow street lined with parked vehicles, a line of cars ahead
  and little clearly demonstrated side clearance; no directly applicable signal
  state is visible enough to establish the stopping cause.
- **Structured:** ego 1.735 m/s, waiting 0 s, 31 objects. O2/O21 CAR overlap
  the corridor at 12.22/20.08 m. Multiple stationary cars lie left of the ego,
  including O7 at (0.48, 2.59) m, so “left lane clear” is unsupported. One stored
  channel age reaches about 0.636 s; this is reception age, not proof that the
  used object geometry is stale.
- **Proposed situation:** `TRAFFIC_LINE / EGO_APPROACHING / NARROW_SIDE_SPACE`.
- **Uniqueness limit:** likely traffic following does not settle the ultimate
  stop cause. A formal STOP/SLOW_DOWN horizon is required; lateral car coordinates
  do not alone establish which are parked, a lane topology or an executable pass.

### countscen4.1 — sample_9bf39a755016136b

- **Visible:** lead traffic on a narrow street, parked van to the left and
  closely spaced vehicles to the right and ahead. No unobstructed bypass is shown.
- **Structured:** ego 0 m/s, waiting ≥2.92 s, 22 objects. O1/O12 CAR overlap
  the corridor at 10.12/16.78 m. Stationary left-side cars occur near ±3 m lateral
  offset; several moving right-side actors exist. Planner signal reference
  around 209.21 m does not establish a signal cause here.
- **Proposed situation:** `TRAFFIC_LINE / EGO_STOPPED / LATERAL_OCCUPANCY`.
- **Uniqueness limit:** WAIT can be a sensible canonical target for keeping place
  in a queue. It should not be justified by an invented red signal or by treating
  each nearby object as a verified timed manoeuvre conflict.

### scen7.1 — sample_58d61bfa8fa66341

- **Visible:** a stopped-looking coach fills the approach; tram rails pass to
  its left, work barriers further left, parked vehicles on the right. A single
  frame does not prove loading, a bus stop, indicator flashing or an emergency.
- **Structured:** ego 0 m/s, waiting ≥11.28 s, 16 objects. O10 BUS overlaps the
  corridor at 12.67 m, speed 0.10 m/s, stationary ≥6.03 s. Other lateral objects
  have stationary lower bounds up to 30 s. Route, lane and legality fields are null.
- **Proposed situation:** `STATIONARY_COACH / CAUSE_UNRESOLVED /
  ALTERNATIVE_PATH_UNVERIFIED`.
- **Uniqueness limit:** a useful passing **candidate** may be worth evaluating,
  but “passing clear” or “no objects in the way” is not established. WAIT,
  CONSIDER_PASSING_LEFT and ABSTAIN overlap under the current weakly specified
  candidate threshold. This is a particularly important policy/annotation example.

## Small proposed code vocabulary from this partition

Keep action identifiers as requested, but factor the explanation into short
separate fields. Suggested situation/cue codes are proposals, not assigned GT:

- Context: `SIGNAL_QUEUE`, `TRAFFIC_QUEUE`, `STATIONARY_LEAD`,
  `STATIONARY_COACH`, `CAUSE_UNRESOLVED`.
- Ego state: `STOPPED`, `CREEPING`, `APPROACHING`; define their thresholds and
  time horizon once in the annotation contract instead of letting each model choose.
- Alternative-path facts: `BARRIER`, `RESERVED_MARKING`, `LATERAL_ACTORS`,
  `UNVERIFIED`. Do not collapse all these into `BLOCKED` or turn `UNVERIFIED`
  into `CLEAR`.
- Evidence: supporting structured IDs plus scene-level image cue codes such as
  `RED_SIGNAL_VISIBLE`, `TRAFFIC_LINE_VISIBLE`, `BUS_MARKING_VISIBLE`,
  `TRAM_INFRASTRUCTURE_VISIBLE`. No unverified visual actor-to-ID mapping.

For each unchosen action, require one decisive reason code, possibly shared:
`TRAFFIC_WAIT_PRIORITY`, `EGO_ALREADY_STOPPED`, `STOP_TARGET_PENDING`,
`NO_CANDIDATE_EVIDENCE`, `LANE_TOPOLOGY_UNKNOWN`, `LEGALITY_UNVERIFIED`,
`SIDE_OCCUPANCY`, `INSUFFICIENT_CAUSAL_CONTEXT`. A reason for nonselection need
not claim the action is physically impossible: an action can be feasible but
lower priority under the canonical policy.

## Main contract conflicts to resolve

1. **One physical truth versus one benchmark target:** a deterministic label is
   possible only after fixing policy and horizon. The current observations do
   not logically exclude every other plausible next action.
2. **STOP / SLOW_DOWN / WAIT:** four creeping and four approaching cases expose
   overlap. Define STOP as a target to reach standstill, WAIT as maintaining an
   already-established stop, and SLOW_DOWN only when no stop target is currently
   supported, or adopt another explicit exclusive policy. Do not falsely label
   moving samples already stopped merely to obtain a WAIT label.
3. **WAIT / ABSTAIN:** unknown alternatives do not erase a supported reason to
   wait at red; unknown stopping cause and no candidate evidence require a
   separate policy decision. Otherwise one action is scored wrong for arbitrary reasons.
4. **Lane change / passing:** require an adjacent same-direction lane fact for
   lane change; a generic visible open patch does not establish it. Passing a
   local obstruction is a different candidate. Unknown topology cannot be
   silently assigned to whichever code an annotator prefers.
5. **Token budget:** nine original actions imply eight nonselection explanations
   per output. Short reason codes or a fixed-order vector can reduce output
   length, but omission of nonselected actions would violate the user's requirement.
6. **Understanding evaluation:** score situation/cue correctness, actor grounding,
   decision correctness and consistency of rejection reasons separately. The same
   WAIT action can arise in a red-signal queue or an unresolved stationary-coach
   scene; action-only accuracy cannot distinguish them.

## Verification and implementation status

Completed the assigned 15/15 images and 15/15 full JSON/manifest reads; subsequent
compact readout checked speeds, waiting counters, every corridor actor and lateral
actors directly from these files. Reconfirmed all route/left-lane fields remain
unknown. No test sample was opened or altered. No production implementation,
automatic reference annotation or behavioural model test was attempted.
