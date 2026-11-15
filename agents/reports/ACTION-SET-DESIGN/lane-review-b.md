# Named-field lane review — training partition B

15 November 2026. Analysis only. Read the user's attached `Pasted text.txt` as a
provisional named-field construct, not as annotations matched to scene IDs.
Its repeated numbers cannot be used to identify samples.

## Checks actually performed

Reopened and individually displayed **all 16/16 assigned `camera.jpg` images**
using `view_image`. Read the corresponding training JSON route/lane fields;
all remain unknown. No test sample, mixed-split notebook, global scene registry,
or other partition was opened. Only this report was written.

Evidence paths are defined by `/tmp/action-design-training-2.json`, and each
scene/sample identity is also listed in `training-b.md`. All images are from
`samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/`.

## Field conventions

- `N` is the number of **clearly assessable local same-approach motor lanes** at
  the pictured cross-section, not the total road topology. A physically visible
  marked bus lane is included in N and separately typed; this does not grant ego
  access. Pure parking, cycle space, tram-only/hatching and opposing lanes are not
  counted. `U` means a reliable count cannot be established from this frame.
- `ego_index` is one-based, left-to-right within the same-approach lanes; use U
  where the local approach cannot be established. `ego_index=1` may remain known
  even when the total N is obscured, if the left approach boundary is clear.
- `turns` records **visible lane-arrow permissions**, with L/S/R = left/straight/
  right. U means no complete reliable arrow mask is visible. It is not the planned
  ego route or proof that a route-compatible change is legal.
- Side types describe the immediately adjacent space, not a clear/safe gap.
  A bus marking establishes a special-use marking, not ego-specific legal access.
  Vehicle orientation/visible fronts can support opposing direction; the sign of
  a structured velocity alone is not used as a lane-direction label.

## Per-case lane observations

| Training scene | N | ego_index | Visible turn mask | Immediate left space | Immediate right space | Main interpretation / counterexample |
|---|---:|---:|---|---|---|---|
| countscen1.2.1 | 2 | 2 | ego U; left U | Same-approach lane, occupied by truck/queue | Approach edge / grass-side verge | Red signal and queued cars; the left lane is not empty. Ego is still moving 1.421 m/s. |
| countscen1.4 | 2 | 2 | **ego [S,R]; left [L]** | Same-approach **left-turn** lane | Kerb / sidewalk-cycle-side space | Clear example for recording two allowed ego-lane movements without inferring the selected route. Red queue; left turn lane is not interchangeable for every route. |
| countscen1.7 | 2 | 2 | ego U; left U (arrows occluded) | Same-approach lane occupied by cars | Kerb / cycle-parking and footway | Queue; no confidently classified signal colour in this review. Do not invent STRAIGHT from the image's road orientation. |
| countscen1.11 | 1 | 1 | ego U | Hatched separation / tram space | Marked parking / parked cars | Red signal and queue. Apparent width left is not an adjacent ordinary same-direction lane. |
| countscen1.14 | 3 | 3 | ego U; adjacent masks U | Same-approach lane, densely occupied | Kerb / cycle-path-side space | **Visible green signals + standing queue**. WAIT reason must be queue, not RED_CUE. Green does not establish clear forward progress. |
| countscen1.20 | U | U | ego U | Tram-bearing approach space occupied by vehicles; exact general-lane status U | Kerb / crossing and cycle-side space | Red signal, queue, people/cycles at junction. Two approach streams are visible, but this frame does not certify how many are ordinary ego-accessible lanes. |
| countscen1.25 | 2 (includes bus-marked lane) | 1 | **ego [L]**; bus-side U | Traffic island / separated road space | **BUS-marked lane** | Red signal. Empty-looking right space cannot be treated as an ordinary available lane; ego access and planned turn remain separate questions. |
| countscen1.28 | U (at least 2 visible) | 1 | **ego [L]**; right U | Kerb / island-side boundary | Same-approach lane with queued car; possible farther lane partly occluded | Red queue, scooter between vehicles. Count all lanes only if the occluded far-right topology is independently verified. |
| countscen1.31 | 2 (includes bus-marked lane) | 1 | ego U (partial marking only); right U | Traffic island / railing | **BUS-marked lane** | Red signal and queue. A lane count of 2 alone fails to encode that the right-side space is special-use. |
| countscen3.1 | 2 | 2 | ego U (**right branch visible**, full mask hidden by truck); left [S] | Same-approach straight-marked lane | Kerb / footway | Stopped truck at red light. Truck class does not imply local delivery obstruction. Do not complete the ego arrow mask from an occluded marking. |
| countscen3.4 | 1 | 1 | ego U | Hatched separation / tram space | Parking / parked cars | Multi-car queue. Neither parking nor tram/hatching is an ordinary lane-change alternative. |
| countscen3.8 | 2 | 2 | ego U; left U (distant arrow not confidently resolved) | Same-approach marked lane | Kerb / cycle-parking and sidewalk | Leading stationary vehicle and junction context; stop cause not confirmed. Same-direction lane presence does not establish availability or matching turn permissions. |
| countscen3.11 | 1 | 1 | ego U | Hatched traffic island, opposing carriageway beyond | Kerb / verge | Long queue. Left-side oncoming traffic beyond separation is not an adjacent same-direction lane. |
| countscen3.16 | 2 | 1 | ego U; right U | **Barrier / bridge railing** | Same-approach lane with visible truck traffic | Lead truck near lane divider; no arrow-based route established. One must not propose left passing through the barrier; right traffic requires interaction/gap checks. |
| scen5.2 | U | U | ego U; left U | Marked road space, direction/topology **unresolved** from frame | Bus-stop kerb / pedestrians | Bus-stop context; front image does not establish boarding, flashing indicators or a safely usable same-direction passing lane. |
| scene2.2 | **2** | **2** | ego U; left U | **Same-approach lane**, with moving actors reported; opposing traffic is farther left beyond the double centre line | **Marked parking / parked cars** | Stationary leader with a same-direction left-lane candidate, but left-side traffic and unknown rear gap prevent any LEFT_CLEAR or safe-change certificate. No BIG_GAP clearance certificate follows from the visible open area. |

This is a conservative image audit. U is deliberately retained where lane arrows
or topology are occluded. The named fields are proposed visual annotations;
they must not silently replace the unknown structured map facts as verified data.

### Review correction: scene2.2

Reopened the original camera frame after the coordinator identified a topology
error in the initial row. The dashed boundary immediately left of the ego is
distinct from the double centre line farther left. The oncoming vehicle fronts
are beyond that farther centre separation; they must not be assigned to the
ego's immediate left neighbour. This combined road geometry supports two local
same-approach lanes with the ego in lane 2, rather than the original incorrect
`1 / 1 / OPPOSING` assertion.

The structured crosscheck is consistent with this distinction: O2 has
`forward=-0.67, left=3.35, longitudinal_velocity=+10.89 m/s`; O1 is at
`forward=39.29, left=3.16, longitudinal_velocity=+11.92 m/s`; O3 is rear-left at
`forward=-21.93, left=3.79, longitudinal_velocity=+9.82 m/s`. The opposing-motion
actor O13 is farther left at `left=7.56` with longitudinal velocity −12.31 m/s.
These are crosschecks of the spatial interpretation, **not lane assignments from
velocity alone or verified image-to-O-ID correspondences**. Lane permissions,
planned route, ego-specific legality and rear-gap safety remain unknown.

## Small revision close to the user's construct

Keep the compact, named fields rather than an opaque rejection vector:

```yaml
action: WAIT
reason_code: QUEUE_AHEAD
num_lanes_in_same_direction: 3
position: RIGHT_LANE
heading_lane: UNKNOWN
left_space: SAME_DIRECTION_LANE
right_space: CYCLE_PATH_OR_KERB
maneuver_possible: NO_QUEUE_BYPASS
```

This illustrative record describes the kind of evidence visible in
`countscen1.14`; it is not a final annotation or a declaration of rear clearance.
If retaining `heading_lane`, define it explicitly as allowed directions of the
**current lane**, not the ego's selected heading. Prefer the less ambiguous
name `lane_directions` when changing field names is acceptable:

```yaml
lane_directions: [STRAIGHT, RIGHT]
```

For `countscen1.4` this mask is visible; `route_direction` is nevertheless UNKNOWN.
Do not write `NO_OTHER_LANES_ARE_TURN_LANES_IN_OTHER_DIRECTIONS` without a known
route and all relevant adjacent-lane masks. More specific compact alternatives:

- `NO_QUEUE_BYPASS`: waiting is due to a queue, independent of a lane being empty.
- `OTHER_LANE_DIFFERENT_TURNS`: only if the required direction and other-lane mask
  actually conflict, not merely because an arrow differs.
- `OPPOSING_TRAFFIC`: oncoming space is not a same-direction lane; any passing
  candidate needs separate oncoming/gap evidence.
- `BUS_LANE_ACCESS_UNKNOWN`: visible special-use marking, ego access unverified.
- `NO_ADJACENT_LANE`: barrier, kerb, parking or other positively observed
  non-lane boundary; do not use merely because map fields are null.
- `GAP_UNKNOWN`: rear/passing gap is not established by the front frame.

The attachment also combines `CONSIDER_PASSING_RIGHT` with
`LEFT_LANE_SAME_DIRECTION` in one provisional line. Those facts do not support one
another: preserve explicit direction matching, and distinguish **lane change**
to an adjacent same-direction lane from **passing** using other traversable space.

For a required reason per unchosen action, named optional/required action entries
are more readable than a fixed vector. They can use the same small vocabulary,
e.g. `rejected_actions: {CONSIDER_LANE_CHANGE_LEFT: OPPOSING_TRAFFIC}`. A shared
`maneuver_possible` sentence cannot by itself specify which of the eight
alternatives was rejected and why. The selected action must have its own reason;
the attachment's rule `CONTINUE` cannot be justified by RED_CUE is appropriate,
but BIG_GAP also needs a defined measured extent rather than impression alone.
