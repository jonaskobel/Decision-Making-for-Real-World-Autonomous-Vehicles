# ACTION-SET-DESIGN — Training audit A

Date: 15 November 2026. Mode: analysis/design only. No production, sample or test files changed.

## Scope and evidence actually inspected

All 16 assigned camera images were opened individually with `view_image` at their original 960 × 600 size. All 16 `sample_data.json` and all 16 corresponding `manifest.json` were read. Current `experiments/actions/semantic_maneuvers_v1.yaml`, `experiments/system_prompts/semantic_advisor_v1.md`, `agents/AGENTS.md` and `agents/PROJECT_CONTEXT.md` were read. No test sample, prior mixed-split notebook/output, external dataset or plot HTML was opened.

Source base: `samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/`. Each case below gives its exact scene/sample directory; the inspected files are `camera.jpg`, `sample_data.json` and `manifest.json` beneath that directory.

Across these 16 cases, all route/left-lane fields are null, all object lane assignments and predicted-conflict fields are null, mapped semantics are unavailable, signal state is null and the signal is not associated with ego. All corridors use `planned_trajectory`; waiting causal relationship is `not_established`; the trigger group is always `stopped_vehicle`. These do not negate visible semantic cues, but they bound claims about lane availability, legality, dynamic clearance and stopping cause. Object IDs below refer to JSON only and are not visual-to-object matches. Distances are XY reference-point distances; stationary durations are lower bounds.

Candidate categories below are proposal vocabulary, not completed ground-truth labels or claims of unique physically correct actions.

## Individual cases

### 1. countscen1.1

Source: `countscen1.1/sample_03bb9c7328dc62ab/`.

- **Visible evidence:** Truck immediately ahead, other cars ahead/left, multiple visibly red signal heads and a marked left-side traffic lane. No visible loading or maintenance activity.
- **Structured evidence:** ego 0.468 m/s; observed waiting 0.20 s (lower bound); 4 selected objects. Corridor-overlap actors: O2 TRUCK 11.5 m, v=0.07 m/s, stationary ≥6.03 s. Nearby examples: No additional selected non-corridor actor within 10 m; this does not establish an empty side/rear.
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** The truck is not established as a local obstruction. Queue/signal waiting is supported at scene level; left-lane existence in the image is not legal/clear-lane availability. Ego is still creeping, so WAIT versus STOP/SLOW_DOWN requires an explicit target-policy definition. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 2. countscen1.3

Source: `countscen1.3/sample_06f16297dbcb71d3/`.

- **Visible evidence:** Several cars form a line ahead. The nearest car shows brake lights. A right-side red signal head and another head with a different colour are visible; other vehicles move in the left-side roadway.
- **Structured evidence:** ego 0.000 m/s; observed waiting 2.10 s (lower bound); 19 selected objects. Corridor-overlap actors: O1 CAR 10.2 m, v=0.01 m/s, stationary ≥6.03 s; O12 CAR 17.0 m, v=0.04 m/s, stationary ≥4.59 s; O13 CAR 24.7 m, v=0.01 m/s, stationary ≥5.31 s. Nearby examples: O16 BICYCLE (f=2.2, l=-5.5) m, v=0.05 m/s; O14 CAR (f=-7.8, l=5.5) m, v=11.26 m/s
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** A signal state must be associated with the intended route, not copied from any visible head. This is a strong ordinary-queue scene, not a clearly isolated obstruction. A moving rear-left CAR in JSON also prevents claiming an empty left side. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 3. countscen1.6

Source: `countscen1.6/sample_1200094dff19fc7e/`.

- **Visible evidence:** A line of cars occupies the ego roadway. A grass-separated tram reservation is on the left; a van and parked vehicles are on the right.
- **Structured evidence:** ego 0.392 m/s; observed waiting 0.30 s (lower bound); 43 selected objects. Corridor-overlap actors: O1 CAR 10.5 m, v=0.03 m/s, stationary ≥1.67 s; O9 CAR 17.6 m, v=0.08 m/s, stationary ≥3.17 s; O13 CAR 25.9 m, v=0.02 m/s, stationary ≥5.94 s; O25 CAR 32.2 m, v=0.11 m/s, stationary ≥0.88 s. Nearby examples: O10 CAR (f=0.3, l=-5.9) m, v=0.12 m/s; O8 CAR (f=-4.9, l=-5.7) m, v=0.04 m/s; O34 BICYCLE (f=1.7, l=-8.4) m, v=0.05 m/s
- **Candidate scene category:** `TRAFFIC_QUEUE_CUES`.
- **Ambiguity / required annotation:** Do not encode LEFT_LANE_AVAILABLE from the open-looking tram reservation. Neither lane change nor passing is shown feasible. Ego is creeping rather than exactly stopped; the STOP/WAIT boundary needs policy. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 4. countscen1.9

Source: `countscen1.9/sample_857e3b2d40f4ee73/`.

- **Visible evidence:** A car ahead has brake lights on; multiple red signal heads face the approach. A same-facing car is immediately to the left, and a bicycle/footway is at the right.
- **Structured evidence:** ego 1.707 m/s; observed waiting 0.00 s (lower bound); 7 selected objects. Corridor-overlap actors: O3 CAR 11.8 m, v=0.10 m/s, stationary ≥6.66 s. Nearby examples: O2 CAR (f=3.3, l=2.8) m, v=0.02 m/s
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** The moving ego has no observed waiting episode. WAIT as a literal already-stopped state would be wrong. A strategy to remain behind signal traffic is supported, but STOP versus SLOW_DOWN cannot be uniquely resolved from scalar speed and centre distance alone. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 5. countscen1.13

Source: `countscen1.13/sample_4aa9821a0ab6366e/`.

- **Visible evidence:** A car ahead, a red signal, and many cyclists/pedestrians crossing the junction are visible simultaneously. Tram rails run through the scene.
- **Structured evidence:** ego 0.659 m/s; observed waiting 0.00 s (lower bound); 47 selected objects. Corridor-overlap actors: O1 CAR 11.2 m, v=0.05 m/s, stationary ≥6.04 s; O4 PEDESTRIAN 18.0 m, v=1.51 m/s, stationary ≥0.00 s; O14 BICYCLE 24.4 m, v=2.28 m/s, stationary ≥0.00 s; O16 BICYCLE 22.1 m, v=2.74 m/s, stationary ≥0.00 s; O17 CAR 27.2 m, v=8.82 m/s, stationary ≥0.00 s; O22 BICYCLE 22.9 m, v=2.32 m/s, stationary ≥0.00 s; O43 PEDESTRIAN 22.1 m, v=3.66 m/s, stationary ≥0.00 s. Nearby examples: No additional selected non-corridor actor within 10 m; this does not establish an empty side/rear.
- **Candidate scene category:** `SIGNAL_AND_VRU_CROSSING_CUES`.
- **Ambiguity / required annotation:** This is a counterexample to forcing one exclusive factual cause: red-light waiting and yielding to crossing actors can both hold. Use separate evidence flags, or define an explicit primary-cause priority. Do not map visible people/bicycles to O-IDs without projection. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 6. countscen1.19

Source: `countscen1.19/sample_33812383a23fd1b2/`.

- **Visible evidence:** A car ahead with brake lights and additional traffic in the distance; a large bus occupies the left-side roadway. Straight/right lane arrows are visible. The relevant signal colour is not readable from this frame.
- **Structured evidence:** ego 3.137 m/s; observed waiting 0.00 s (lower bound); 12 selected objects. Corridor-overlap actors: O2 CAR 15.8 m, v=0.01 m/s, stationary ≥8.20 s; O11 CAR 23.9 m, v=0.16 m/s, stationary ≥0.81 s. Nearby examples: O6 BICYCLE (f=0.7, l=-8.0) m, v=0.01 m/s; O3 CAR (f=-6.0, l=-7.5) m, v=0.17 m/s
- **Candidate scene category:** `TRAFFIC_QUEUE_CUES`.
- **Ambiguity / required annotation:** A stationary corridor object plus a bus at the left supports cautious queue approach, not a proven local obstruction or free left lane. Ego is moving at over 3 m/s, so a static WAIT label obscures the actual phase. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 7. countscen1.24.1

Source: `countscen1.24.1/sample_b1eabb79f1aaec4e/`.

- **Visible evidence:** Car ahead at a junction with visible red signals and lateral crossing traffic. Lane arrows and a traffic island constrain the layout.
- **Structured evidence:** ego 2.386 m/s; observed waiting 0.00 s (lower bound); 9 selected objects. Corridor-overlap actors: O1 CAR 12.5 m, v=0.07 m/s, stationary ≥8.46 s. Nearby examples: No additional selected non-corridor actor within 10 m; this does not establish an empty side/rear.
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** Route direction is unknown despite visible directional arrows. Do not select a turn-lane change merely because its pavement is open. The ego is approaching; a unique STOP versus SLOW_DOWN reference needs a declared braking/phase policy. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 8. countscen1.27

Source: `countscen1.27/sample_1c994f21dda1c3da/`.

- **Visible evidence:** Car ahead with brake lights at a red-signal junction; cyclists on the right and vehicles moving through nearby lanes. A tram corridor lies left.
- **Structured evidence:** ego 0.000 m/s; observed waiting 1.42 s (lower bound); 22 selected objects. Corridor-overlap actors: O2 CAR 10.1 m, v=0.06 m/s, stationary ≥6.06 s. Nearby examples: O5 CAR (f=1.4, l=2.9) m, v=5.34 m/s; O4 PEDESTRIAN (f=3.2, l=-2.3) m, v=4.38 m/s; O19 CAR (f=-5.4, l=0.1) m, v=0.21 m/s
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** WAIT is a plausible canonical traffic-wait target because ego is stopped, provided the policy accepts scene-level signal/queue evidence. STOP can remain physically compatible without an explicit phase distinction. Nearby lateral actors and rear gaps remain unresolved. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 9. countscen1.30

Source: `countscen1.30/sample_40eb58c3b4533835/`.

- **Visible evidence:** Two cars ahead near a red-signal junction; another same-facing car in the left lane. No visible isolated-work or breakdown activity.
- **Structured evidence:** ego 0.770 m/s; observed waiting 0.00 s (lower bound); 3 selected objects. Corridor-overlap actors: O2 CAR 11.0 m, v=0.02 m/s, stationary ≥6.03 s; O3 CAR 17.3 m, v=0.11 m/s, stationary ≥4.41 s. Nearby examples: No additional selected non-corridor actor within 10 m; this does not establish an empty side/rear.
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** The scene supports ordinary traffic waiting. Ego still moves, and neither the overtaking lane nor signal association is certified by JSON. Separate cause classification from the instantaneous action phase. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 10. countscen2.1

Source: `countscen2.1/sample_55123043756d66da/`.

- **Visible evidence:** A long line of cars extends to red signals; adjacent traffic and a large vehicle farther ahead. Raindrops obscure parts of the frame.
- **Structured evidence:** ego 0.500 m/s; observed waiting 0.02 s (lower bound); 10 selected objects. Corridor-overlap actors: O3 CAR 18.1 m, v=0.04 m/s, stationary ≥6.03 s; O4 CAR 25.6 m, v=0.03 m/s, stationary ≥5.58 s; O9 CAR 10.5 m, v=0.16 m/s, stationary ≥0.90 s; O10 CAR 33.2 m, v=0.06 m/s, stationary ≥0.63 s. Nearby examples: O5 CAR (f=2.0, l=9.6) m, v=11.80 m/s
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** This is queue evidence even though the planner signal reference is absent. Image obstruction should be an evidence-quality flag, not an automatic local-obstruction label. Speed near 0.5 m/s makes hard STOP/WAIT thresholding especially sensitive. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 11. countscen3.3

Source: `countscen3.3/sample_0b2cb93897a2f748/`.

- **Visible evidence:** A long queue on a narrow curved road marked BUS. Guardrails and a lower tram/road corridor occupy the left; grass/footway lies to the right.
- **Structured evidence:** ego 0.000 m/s; observed waiting 1.82 s (lower bound); 16 selected objects. Corridor-overlap actors: O1 CAR 11.5 m, v=0.79 m/s, stationary ≥0.00 s; O3 CAR 19.6 m, v=0.02 m/s, stationary ≥6.03 s. Nearby examples: O11 CAR (f=-5.2, l=0.1) m, v=0.26 m/s
- **Candidate scene category:** `TRAFFIC_QUEUE_CUES`.
- **Ambiguity / required annotation:** The nearest JSON corridor actor is already moving slowly while a farther actor remains stationary. A single STOPPED_CAR description loses this distinction. No ordinary adjacent lane is visibly established; BUS marking does not alone settle route legality. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 12. countscen3.7

Source: `countscen3.7/sample_e47e87586dcf00be/`.

- **Visible evidence:** A line of cars/vans/trucks ahead. Several signal heads and adjacent occupied traffic lanes are visible; signal colours differ by head.
- **Structured evidence:** ego 0.000 m/s; observed waiting 2.54 s (lower bound); 16 selected objects. Corridor-overlap actors: O3 CAR 11.0 m, v=0.03 m/s, stationary ≥6.04 s; O13 CAR 18.3 m, v=0.00 m/s, stationary ≥6.04 s. Nearby examples: O1 TRUCK (f=-0.4, l=3.1) m, v=0.65 m/s; O6 CAR (f=-4.9, l=-2.8) m, v=0.02 m/s; O2 TRUCK (f=-8.7, l=0.0) m, v=1.52 m/s
- **Candidate scene category:** `SIGNAL_QUEUE_CUES`.
- **Ambiguity / required annotation:** Queue evidence is strong; selecting an arbitrary visible green head would be a comprehension error. The left-side vehicle is close in JSON. The correct queue interpretation must be scored separately from a WAIT answer. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 13. countscen3.10

Source: `countscen3.10/sample_6c93b894831f49e3/`.

- **Visible evidence:** A dense line of cars ahead on an urban street. Parked cars border the left, while taxis/vans/other vehicles occupy the right-side roadway.
- **Structured evidence:** ego 0.000 m/s; observed waiting 1.42 s (lower bound); 27 selected objects. Corridor-overlap actors: O11 CAR 26.1 m, v=0.09 m/s, stationary ≥6.07 s; O15 CAR 10.3 m, v=0.07 m/s, stationary ≥6.07 s; O25 CAR 17.8 m, v=0.00 m/s, stationary ≥2.27 s; O27 CAR 23.5 m, v=0.02 m/s, stationary ≥1.36 s. Nearby examples: O4 CAR (f=-1.7, l=-2.4) m, v=1.71 m/s; O17 CAR (f=2.2, l=4.8) m, v=0.04 m/s; O10 TRUCK (f=-4.6, l=3.8) m, v=0.10 m/s
- **Candidate scene category:** `TRAFFIC_QUEUE_CUES`.
- **Ambiguity / required annotation:** There is no visually established isolated blockage or empty bypass channel. Near-side cars and bicycles are present in JSON, but lane assignments are unknown. Cause QUEUE and side OCCUPIED/UNRESOLVED should not be collapsed into one vague obstruction label. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 14. countscen3.15

Source: `countscen3.15/sample_7554634538856880/`.

- **Visible evidence:** A close car ahead with brake lights, several more vehicles extending forward, parked cars at left and occupied vehicle space at right.
- **Structured evidence:** ego 0.000 m/s; observed waiting 4.88 s (lower bound); 25 selected objects. Corridor-overlap actors: O1 CAR 8.5 m, v=0.07 m/s, stationary ≥6.03 s; O18 CAR 22.7 m, v=0.03 m/s, stationary ≥6.03 s. Nearby examples: O4 CAR (f=1.0, l=-3.0) m, v=0.00 m/s; O17 CAR (f=-5.3, l=0.1) m, v=0.07 m/s; O2 CAR (f=-5.9, l=-3.3) m, v=0.39 m/s
- **Candidate scene category:** `TRAFFIC_QUEUE_CUES`.
- **Ambiguity / required annotation:** A nearby white commercial vehicle farther ahead is not proof of a delivery obstruction. WAIT is a plausible canonical stationary-queue target, but the image does not prove the ultimate cause of the queue or all lateral maneuver constraints. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 15. scen5.1

Source: `scen5.1/sample_4ca178595c820c14/`.

- **Visible evidence:** A large truck is stopped close to the right kerb, obscuring the road ahead. Double centre markings are visible on the left; a bus faces the camera on that side.
- **Structured evidence:** ego 0.000 m/s; observed waiting 1.92 s (lower bound); 3 selected objects. Corridor-overlap actors: O1 TRUCK 13.2 m, v=0.12 m/s, stationary ≥6.03 s. Nearby examples: No additional selected non-corridor actor within 10 m; this does not establish an empty side/rear.
- **Candidate scene category:** `STOPPED_VEHICLE_CAUSE_UNRESOLVED`.
- **Ambiguity / required annotation:** This is the important unresolved-truck counterexample: neither queue nor a permanent/local obstruction is established. The opposite-facing bus and road markings preclude NO_OBJECTS_IN_THE_WAY. Whether passing is a candidate requires missing legality/oncoming/horizon information; ABSTAIN versus WAIT needs explicit epistemic policy. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

### 16. scene2.1

Source: `scene2.1/sample_37fbd455b0f1f905/`.

- **Visible evidence:** A car close to the right kerb has a visible blue roof light. Two people stand beside it; the visible road beyond is relatively open. A single frame does not establish flashing.
- **Structured evidence:** ego 1.746 m/s; observed waiting 0.00 s (lower bound); 4 selected objects. Corridor-overlap actors: O2 CAR 12.0 m, v=0.18 m/s, stationary ≥6.66 s; O4 UNKNOWN 14.7 m, v=0.22 m/s, stationary ≥0.72 s. Nearby examples: O1 CAR (f=-0.8, l=3.3) m, v=9.98 m/s
- **Candidate scene category:** `LOCAL_ACTIVITY_OR_EMERGENCY_CUES`.
- **Ambiguity / required annotation:** Local activity cues distinguish this from a routine signal queue. They do not establish a particular police instruction, the legal ability to pass, or a temporal sequence. Ego still moves and a fast rear-left CAR exists in JSON; a clear-left/no-object claim is unsupported. The shared unknown lane/legal/conflict facts above remain unknown. No single final reference action is asserted here.

## Design implications from this partition

1. **Separate observation, interpretation, selected action and alternative status.** A bare `WAIT` can match while confusing a queue, red signal, crossing cyclists or unknown stopped truck. Encode the discriminating facts and inferred cause separately from the action. A visible queue is not a verified cause of its first vehicle stopping.
2. **Use a small reusable fact vocabulary:** `VEHICLE_AHEAD`, `QUEUE_CUES`, `RED_SIGNAL_VISIBLE`, `VRU_CROSSING_VISIBLE`, `LOCAL_ACTIVITY_CUES`, `BLUE_LIGHT_VISIBLE`, `LEFT_TRAM_RESERVATION_VISIBLE`, `LATERAL_ACTOR_PRESENT`, `CAUSE_UNRESOLVED`. These names express evidence, not execution permission. Avoid conflating `RED_SIGNAL_VISIBLE` with a verified ego-associated signal requirement.
3. **Use distinct alternative states:** `SUPPORTED_CANDIDATE`, `KNOWN_UNSUITABLE`, `INSUFFICIENT_EVIDENCE`, `NOT_APPLICABLE`, `LOWER_PRIORITY`. In particular, missing left-lane evidence cannot be compressed into `LEFT_BLOCKED`; no supplied rear actor cannot become `REAR_CLEAR`.
4. **Exactly one benchmark target needs a written canonical policy.** The current action codes mix strategic choice (`WAIT`, `CONSIDER_*`), speed control (`SLOW_DOWN`, `STOP`) and epistemic state (`ABSTAIN`). Several are simultaneously physically compatible. Define the decision layer and precedence before claiming exclusivity. Current data do not establish unique STOP-versus-SLOW_DOWN targets for approaching queues.
5. **Do not force exclusive factual causes.** `countscen1.13` supports both red-signal and crossing-VRU cues. Independent flags or a documented primary-reason priority is necessary. A single `CAR_BLOCKS_ROAD` code is too broad and would misdescribe ordinary signal queues.
6. **Counterfactual reasons for every unchosen action must preserve uncertainty.** For all eight unchosen actions, a compact fixed-order reason slot can be used, but reasons must discriminate `unknown` from `known unsuitable`. A lower-priority action can be physically compatible rather than false. `LOWER_PRIORITY` is a policy explanation, not a sensory fact.
7. **Separate scoring dimensions.** Score scene facts, semantic cause, selected action and completeness/consistency of the eight rejection reasons separately, then report an all-components-correct score. This exposes correct-action/wrong-scene cases. Claimed rationales do not by themselves prove the model's internal causal process.

## Current action-set conflicts illustrated by these cases

- `WAIT` versus `STOP`/`SLOW_DOWN`: ordinary traffic queues occur with ego speeds 0.392, 0.468, 0.500, 0.659, 0.770, 1.707, 2.386 and 3.137 m/s. A target must state whether WAIT is a strategic remain-behind intent or a stationary phase.
- `CONSIDER_LANE_CHANGE_LEFT` versus `CONSIDER_PASSING_LEFT`: apparent lateral pavement may be a tram reservation, opposite direction, restricted roadway or turn lane. Current unknown lane/route semantics do not support a unique maneuver subtype simply from an open-looking image region.
- `WAIT` versus `ABSTAIN`: queue/red-signal evidence is strong in many images, but `scen5.1` has unresolved truck cause and missing alternatives. The policy must specify whether lack of positive progress evidence defaults to waiting or epistemic abstention.
- `LOCAL_OBSTRUCTION_LIKELY` versus `TRAFFIC_RELATED_WAITING_LIKELY`: a truck body alone is not a local-obstruction cue. `countscen1.1` visually supports signal waiting; `scen5.1` remains unresolved; `scene2.1` has genuinely different local activity/blue-light cues.

## Completion and boundaries

Completed 16/16 assigned training cases: 16 original camera images visually inspected; 16 complete sample JSONs and 16 manifests read. No final annotations were written into samples. No model or training run started. No test input was inspected. Only this report was written in the repository.
