# Training-only action-set audit — partition B

15 November 2026. Analysis/design only. No action set, annotation, sample, test,
or production file was changed. This report is an observation audit and design
proposal, **not final ground truth**.

## Scope and evidence actually inspected

All **16/16 assigned `camera.jpg` images were individually displayed at their
native 960×600 resolution using `view_image`**. All 16 corresponding
`sample_data.json` and `manifest.json` documents were read. No test sample,
previous exploration output, external driving dataset, or other training
partition was opened. Current action definitions and system instructions were
read in `experiments/actions/semantic_maneuvers_v1.yaml` and
`experiments/system_prompts/semantic_advisor_v1.md`, together with the project rules.

Exact directory convention for every case below:
`samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/<scene>/<sample>/`.
The inspected files in each directory are the three named above. Scene/sample
identifiers below therefore identify the evidence precisely.

Common limitations in all 16 cases: every `route.*` and `left_lane.*` field is
`null`; object `lane` and `predicted_conflict` are unknown; `activity_cues=[]`
does not establish absence of activity. The saved signal state is unknown and
`associated_with_ego=false` means no established association. Structured
`ego_waiting.causal_relationship=not_established` is not a stop-cause annotation.
Object IDs in the following structured evidence are **not assignments of visible
vehicles to IDs**. Camera semantics and structured object evidence remain separate.
Object distances are XY reference-point distances; stationary durations are
observed lower bounds.

## Case-by-case observations

### countscen1.2.1 — sample_533b83aeb1bbc9b6

- **Image:** a short line of cars ahead, a loaded flatbed truck immediately on
  the left, visible red traffic signal ahead and cross traffic beyond the queue.
- **Structured:** ego 1.421 m/s, waiting-duration field 0 s, 9 selected objects.
  Corridor objects O4 CAR at 11.43 m (0.03 m/s, stationary ≥6.75 s) and O6 CAR at
  18.98 m. O5 TRUCK is close laterally at (2.74, 3.51) m; O1 CAR is left-rear.
- **Candidate situation:** `TRAFFIC_QUEUE` + `VISIBLE_SIGNAL_RED` +
  `APPROACHING_QUEUE`; side space visibly occupied.
- **Ambiguity:** SLOW_DOWN versus STOP requires a defined approach/braking policy;
  WAIT must not imply the ego is already stopped. No basis for bypassing the queue.

### countscen1.4 — sample_b4af25dce616463a

- **Image:** car queue near an urban junction, a visible red signal, pedestrians
  and cyclists ahead, and lane arrows distinguishing the ego-side through/right
  movement from the lane on the left. A bus is visible crossing the far junction.
- **Structured:** ego 0.440 m/s, waiting 0.54 s, 20 selected objects. O2 CAR occupies
  the corridor at 11.89 m (0.04 m/s, stationary ≥6.03 s). O4 PEDESTRIAN is at
  (16.84, −3.62) m with speed 1.39 m/s; multiple bicycle observations occur nearby.
- **Candidate situation:** `TRAFFIC_QUEUE` + `VISIBLE_SIGNAL_RED` +
  `VRU_NEAR_JUNCTION` + `LANE_MARKINGS_DIFFERENT_MOVEMENTS`.
- **Ambiguity:** a visually present left lane is not a verified route-compatible
  alternative. Creeping versus already holding needs an explicit action convention.

### countscen1.7 — sample_b24cb2fc76d8e25a

- **Image:** pickup ahead with other queued cars to its left; traffic lights and
  junction ahead; people/cyclists and a cycle-parking area on the right. Signal
  colour is not confidently classified here from the displayed frame.
- **Structured:** ego 0.579 m/s, waiting 0 s, 14 selected objects. O4 CAR occupies
  the corridor at 10.60 m (0.03 m/s, stationary ≥6.04 s). O5/O7/O8 CAR are at
  forward-left positions; O10 PEDESTRIAN is approximately lateral-right at 4.64 m.
- **Candidate situation:** `TRAFFIC_QUEUE`, `SIGNAL_CONTEXT_UNRESOLVED`,
  `LEFT_NEARBY_ACTORS`, `EGO_MOVING_SLOWLY`.
- **Ambiguity:** WAIT can be a tactical objective, but it is not a measured stopped
  ego state. Explicitly separate immediate longitudinal control from the next
  planner candidate if only one action code must be selected.

### countscen1.11 — sample_4c3f5946c9c56b40

- **Image:** stopped line of vehicles, visible red signal ahead, parked vehicles
  along the right and a hatched area/tram corridor on the left.
- **Structured:** ego 0 m/s, waiting ≥2.04 s, 28 selected objects. Corridor CAR
  objects O1/O20/O21 are at 10.63/16.88/25.51 m, speeds 0.17/0.03/0.04 m/s.
  Multiple nearby right-side objects are represented; rear-left BUS observations
  also exist without lane assignments.
- **Candidate situation:** `TRAFFIC_QUEUE` + `VISIBLE_SIGNAL_RED` + `EGO_STOPPED`.
- **Ambiguity:** WAIT is a strong canonical hold target under a signal/queue
  priority policy; STOP is otherwise also semantically true in v1. Hatched/tram
  space must not become `LEFT_LANE_AVAILABLE`.

### countscen1.14 — sample_09bd7c79caa54d44

- **Image:** dense queues across adjacent traffic lanes while the visible traffic
  signals are **green**. A cyclist is visible on the right-side path.
- **Structured:** ego 0 m/s, waiting ≥2.26 s, 17 selected objects. O2/O12 CAR
  occupy the corridor at 10.21/16.25 m and are effectively stationary. O5/O6/O7
  are forward-left CAR observations; O8 BICYCLE is lateral-right at 4.85 m,
  speed 6.23 m/s.
- **Candidate situation:** `TRAFFIC_QUEUE` + `VISIBLE_SIGNAL_GREEN` +
  `EGO_STOPPED` + `LEFT_NEARBY_ACTORS`.
- **Ambiguity:** this is a valuable distinction from red-signal waiting: the same
  WAIT action can be supported by a queue, **not** by red. Green must not become
  `NO_OBSTRUCTION` or permission to pass the queue. Queue-release timing is unknown.

### countscen1.20 — sample_28a7864437574090

- **Image:** vehicles stopped at a junction, clearly visible red signal, several
  cyclists/pedestrians near the crossing, and tram tracks in the road surface.
- **Structured:** ego 0 m/s, waiting ≥4.70 s, 19 selected objects. O1 CAR occupies
  the corridor at 8.91 m (0.04 m/s, stationary ≥6.06 s). O3/O4 CAR are forward-left;
  pedestrian and bicycle observations occur ahead. Planner intersection geometry
  is unavailable despite the image showing an intersection context.
- **Candidate situation:** `TRAFFIC_QUEUE` + `VISIBLE_SIGNAL_RED` +
  `VRU_NEAR_CROSSING` + `EGO_STOPPED`.
- **Ambiguity:** do not require that the JSON explicitly report an intersection
  before recording visible crossing context. Image semantics are evidence with
  source attribution, not an excuse to overwrite the unknown mapped fields.

### countscen1.25 — sample_a65f6c3864b0f81a

- **Image:** car stopped ahead at red traffic signals. The neighbouring right-side
  lane has a visible BUS marking; lane arrows and a crossing are visible.
- **Structured:** ego 0 m/s, waiting ≥3.52 s, 23 selected objects. O1 CAR occupies
  the corridor at 10.06 m (0.05 m/s, stationary ≥6.03 s); O2/O16 are rear CAR
  observations. Numerous other junction users are selected.
- **Candidate situation:** `VISIBLE_SIGNAL_RED` + `TRAFFIC_QUEUE` +
  `SPECIAL_USE_LANE_VISIBLE_RIGHT` + `EGO_STOPPED`.
- **Ambiguity:** the visible BUS marking is a reason to question normal lane use,
  not verified legal permission/prohibition for the particular ego vehicle. An
  apparently unoccupied side lane is not enough to select a lane change.

### countscen1.28 — sample_5cbb5121c78fd5e9

- **Image:** dense car/scooter traffic at a red-signal junction. A left-turn arrow
  is painted in the ego-side lane; adjacent traffic occupies the right side.
- **Structured:** ego 0.401 m/s, waiting ≥0.16 s, 43 selected objects. Corridor
  objects: O8 BICYCLE 13.51 m, O10 CAR 10.88 m, O12 CAR 3.26 m. Speeds are
  0.03/0.23/0.14 m/s. Many close lateral/rear actors occur in the JSON.
- **Candidate situation:** `TRAFFIC_QUEUE` + `VISIBLE_SIGNAL_RED` +
  `TURN_LANE_MARKING_VISIBLE` + `DENSE_NEARBY_TRAFFIC`.
- **Ambiguity:** the very small centre distance alone is not an immediate hazard
  or bumper clearance. A visible lane arrow does not establish the ego route;
  O8 must not be identified as the visible scooter without projection evidence.

### countscen1.31 — sample_12be351492f3c2e9

- **Image:** queue of vehicles at a red-signal junction, with a traffic island on
  the left and a visibly marked right-side lane. Cross traffic is visible ahead.
- **Structured:** ego 0.353 m/s, waiting ≥0.28 s, 17 selected objects. Corridor
  CAR objects O2/O4/O7 at 10.01/17.21/30.35 m, speeds 0.04/0.32/0.14 m/s.
  O1 CAR is behind at 13.8 m.
- **Candidate situation:** `TRAFFIC_QUEUE` + `VISIBLE_SIGNAL_RED` +
  `EGO_CREEPING_OR_NEAR_STOP`.
- **Ambiguity:** hold/stop priority must be defined for near-zero ego motion.
  Right-lane availability, route compatibility and rear clearance are unverified.

### countscen3.1 — sample_e2d68488d7ee0385

- **Image:** large box truck ahead of the ego at a clearly visible red traffic
  signal, cross traffic beyond the intersection and an adjacent marked lane left.
- **Structured:** ego 0 m/s, waiting ≥9.70 s, 7 selected objects. O3 TRUCK occupies
  the corridor at 11.21 m (0.05 m/s, stationary ≥6.03 s). O1 CAR is lateral-left
  at (−2.39, 13.85) m, speed 8.98 m/s. No planner signal reference is saved.
- **Candidate situation:** `LEAD_TRUCK` + `VISIBLE_SIGNAL_RED` + `EGO_STOPPED`.
- **Ambiguity:** truck class and six stationary seconds do **not** imply delivery
  obstruction. The visible red signal supplies an alternative ordinary traffic
  explanation; candidate passing must not be preferred merely because a truck stops.

### countscen3.4 — sample_ecc07da4d7f431b0

- **Image:** multiple queued cars ahead, parked cars along the right kerb, and a
  hatched/tram corridor on the left. The exact far signal colour is not confidently
  resolved from this image.
- **Structured:** ego 0.476 m/s, waiting ≥0.40 s, 28 selected objects. Corridor
  O2/O26/O17 CAR at 10.53/17.12/24.29 m. O2 is at 0.16 m/s with stationary lower
  bound 3.45 s. Multiple CAR observations lie to the right and a rear-left actor exists.
- **Candidate situation:** `TRAFFIC_QUEUE` + `SIGNAL_CONTEXT_UNRESOLVED` +
  `RIGHT_NEARBY_ACTORS`.
- **Ambiguity:** WAIT versus stopping approach remains a policy question. The
  left tram/hatched corridor is not a verified same-direction lane alternative.

### countscen3.8 — sample_625144cf69d33f13

- **Image:** SUV/jeep-like vehicle ahead in the ego-side lane, more vehicles near
  the junction, lane arrows, a visible red signal further ahead, and curbside
  bicycles/pedestrians. The leading vehicle's exact stopping reason is not proved.
- **Structured:** ego 0.574 m/s, waiting 0 s, 17 selected objects. O2 CAR occupies
  the corridor at 15.82 m (0.08 m/s, stationary ≥6.05 s). O1 TRUCK is behind at
  12.90 m with speed 1.63 m/s; several bicycle observations are right-side/lateral.
- **Candidate situation:** `STATIONARY_LEAD_VEHICLE` + `SIGNAL_CONTEXT_VISIBLE`,
  with `TRAFFIC_QUEUE_PLAUSIBLE` rather than a claimed confirmed local obstruction.
- **Ambiguity:** the front frame cannot tell whether the leader is parked,
  temporarily stopped or following traffic. Annotators must record this unresolved
  cause rather than decide solely from the naming prefix or object class.

### countscen3.11 — sample_00e0ac36cce51422

- **Image:** long queue ahead, a hatched separation/traffic island immediately
  left, oncoming-side traffic farther left. No confidently readable near traffic
  signal state is asserted.
- **Structured:** ego 0.171 m/s, waiting ≥0.86 s, 12 selected objects. Corridor
  O1/O4/O3 CAR at 9.74/16.56/29.23 m; speeds 0.12/0.01/0.04 m/s. O7 CAR is
  lateral-left at (2.34, 15.99) m moving 13.76 m/s. Signal observations are empty.
- **Candidate situation:** `TRAFFIC_QUEUE` + `OPPOSING_OR_SEPARATED_SPACE_VISIBLE_LEFT`
  + `EGO_CREEPING_OR_NEAR_STOP`.
- **Ambiguity:** absence of signal observations is not absence of a signal.
  Geometric space left of the ego is not an available adjacent lane for its route.

### countscen3.16 — sample_ef521ee5afcb4f5e

- **Image:** box truck immediately ahead near a dashed lane boundary, another
  truck visible in the right-side traffic lane and a barrier on the left.
  The leading truck obscures much of the road beyond it.
- **Structured:** ego 0 m/s, waiting ≥3.18 s, 9 selected objects. O1 TRUCK occupies
  the corridor at 10.62 m (0.02 m/s, stationary ≥6.03 s); O3 TRUCK is
  forward-right (13.00, −5.91) m, speed 5.76 m/s. O2/O4 CAR are behind.
- **Candidate situation:** `STATIONARY_LEAD_TRUCK` + `FORWARD_VISIBILITY_LIMITED`
  + `RIGHT_MOVING_ACTOR_REPORTED` + `STOPPING_CAUSE_UNRESOLVED`.
- **Ambiguity:** local delivery obstruction versus traffic-related stop cannot be
  uniquely resolved. The front frame cannot establish rear gap or clear pass path;
  neither WAIT nor CONSIDER_* is uniquely justified without a documented policy.

### scen5.2 — sample_a7099172ef740449

- **Image:** city bus ahead beside a stop/shelter area, pedestrians near its right
  side, and lane space/markings continuing left. Bright bus lamps are visible,
  but a single image does not prove flashing indicators, door status or boarding.
- **Structured:** ego 0 m/s, waiting ≥3.98 s, 3 selected objects. O2 BUS occupies
  the corridor at 11.07 m (0.18 m/s, stationary ≥6.03 s); O1 PEDESTRIAN lies at
  (6.61, −3.86) m, speed 0.09 m/s. Route/lane checks remain unknown.
- **Candidate situation:** `BUS_AT_STOP_CONTEXT` + `PEOPLE_NEAR_STOP` +
  `EGO_STOPPED`; `BOARDING_CONFIRMED` is not supported.
- **Ambiguity:** this case needs specific bus-stop semantics and pedestrian-
  clearance reasoning. WAIT and a passing candidate may both be defensible as
  planner-level policies unless required evidence and priority are fixed.

### scene2.2 — sample_6fa009113300a955

- **Image:** stationary-looking car ahead in the ego lane, vehicles parked along
  the right kerb, moving/through traffic on the left, and a largely open visible
  roadway farther ahead. No clear stopping activity or immediate signal cause is
  visible in this frame.
- **Structured:** ego 2.353 m/s, waiting 0 s, 15 selected objects. O7 CAR occupies
  the corridor at 12.60 m (0.03 m/s, stationary ≥6.57 s). O2 CAR is immediately
  left at (−0.67, 3.35) m moving 10.89 m/s; O3 CAR is left-rear at (−21.93, 3.79) m,
  speed 9.84 m/s. Additional right-side stationary CAR observations exist.
- **Candidate situation:** `STATIONARY_LEAD_VEHICLE` + `LEFT_MOVING_TRAFFIC_REPORTED`
  + `STOPPING_CAUSE_UNRESOLVED` + `EGO_APPROACHING`.
- **Ambiguity:** this is an important negative example for `LEFT_CLEAR`/`NO_OBJECTS_IN_THE_WAY`.
  Lack of JSON lane topology prevents resolving adjacent-lane change versus local
  passing; moving left-side actors require interaction checks. A canonical
  SLOW_DOWN/STOP/ABSTAIN/candidate policy must be declared, not guessed as ground truth.

## Implications for the new action set

1. **Separate observed situation from chosen action.** A compact orthogonal
   signature should distinguish lead type, ego phase, visible signal, queue
   evidence, stop/activity context, side actors/topology and unknown facts.
   countscen1.14 proves why `WAIT` alone misses understanding: its visible signal
   is green, unlike the red-signal waiting scenes. countscen3.1 proves why a
   stopped truck alone must not trigger `LOCAL_OBSTRUCTION`.
2. **Use evidence statuses instead of blanket availability.** Suggested reusable
   codes from this partition: `TRAFFIC_QUEUE`, `SIGNAL_RED_VISIBLE`,
   `SIGNAL_GREEN_VISIBLE`, `STATIONARY_LEAD_VEHICLE`, `BUS_STOP_CONTEXT`,
   `PEOPLE_NEAR_STOP`, `FORWARD_OCCLUDED`, `SIDE_ACTOR_REPORTED`,
   `LANE_TOPOLOGY_UNKNOWN`, `REAR_GAP_UNKNOWN`, `STOP_CAUSE_UNKNOWN`.
   These are proposals, not globally validated class definitions. Never map
   unknown to a negative fact such as `LEFT_UNAVAILABLE` or `ROAD_CLEAR`.
3. **A unique reference requires a canonical policy.** v1 STOP/WAIT/ABSTAIN and
   SLOW_DOWN/STOP overlap, while missing execution checks are explicitly allowed
   with CONSIDER_*. A deterministic precedence table can create exactly one
   benchmark target per complete annotation; it does not prove only one
   physically sensible action exists. Ego phases must have documented thresholds
   or explicit annotations; several cases creep at 0.17–0.58 m/s.
4. **Reject every alternative with a compact typed reason.** Distinguish
   `CONTRAINDICATED` (e.g. queue should not be bypassed), `NOT_ESTABLISHED`
   (lane topology/gap unknown), `NOT_APPLICABLE` (already stopped), and
   `LOWER_PRIORITY` (another allowed candidate wins the canonical rule).
   The latter avoids falsely claiming that an unchosen candidate is impossible.
   Use an explicit fixed action order or required keys for all nine existing
   action codes; exactly one is SELECTED and the other eight receive a code.
5. **Scene-level visual evidence versus object-specific geometry must stay
   separate.** Codes can cite an observed red signal at scene level while the
   structured signal association remains unknown. Do not attach a visible person
   or car to an O-ID without the missing projection evidence.

No final per-scene action labels were assigned in this audit. The cases support
a codebook and annotation instructions; remaining ambiguities need explicit
reference-policy decisions and human verification before scoring predictions.
