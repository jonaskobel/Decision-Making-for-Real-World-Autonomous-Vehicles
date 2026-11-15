# ACTION-SET-LANE-REVISION — Training partition A

Date: 15 November 2026. Analysis only. All **16/16 assigned original camera images were individually reopened and visually inspected again** for this follow-up, using four groups of four original 960×600 images with `view_image`. No test data, mixed-split exploration or scene registry was opened. The user-supplied `Pasted text.txt` construct was read; its line numbers were not mapped to scene identifiers or treated as ground truth.

The full 16 sample/manifest pairs were inspected in the preceding training audit. For this follow-up, JSONs for countscen3.10, countscen3.15, scen5.1 and scene2.1 were read again to check lateral actors. Exact sample IDs and source paths are recorded in [training-a.md](training-a.md); all cases below refer to the same training-only directory identities.

## Conventions

- `n` = assessable parallel same-approach motor lanes in the visible segment, **including an explicitly marked bus lane**; bus eligibility is a separate fact. A tram reservation is not silently counted as an ordinary motor lane. If exact inclusive count is not confident, `U`.
- `index` is 1-based from left to right among those lanes; it is `U` if the count/layout is not established. Relative rightmost position can be visibly known even if the numeric index is unknown.
- `ego arrows` are visible pavement movement markings, not the planned route. `S|R` means both markings are supported; `U` means occluded/unreadable, **not** STRAIGHT. Upright signs are mentioned separately when relevant.
- Side-space types are visual interpretations at scene level. They do not establish exact legality, rear-gap safety, ego route or image-to-object ID correspondences.
- These are provisional visual annotations for codebook design. In particular, counts/turn markings require human confirmation before they become scored ground truth.

## Sixteen case rows

| Scene | n | Ego index | Ego arrows | Immediate left space | Immediate right space | Decisive semantic distinction / limitation |
|---|---:|---:|---|---|---|---|
| countscen1.1 | 3 | 3 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Red-signal/queue cues; not a local truck-obstruction label. Ego arrow is hidden by the truck; middle-lane S and leftmost L markings are visible. |
| countscen1.3 | 2 | 2 | S / R | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Queue with signal context. Ego combined straight/right arrow is clear; left lane has different movement marking, but ego planned route is unknown. |
| countscen1.6 | 1 | 1 | U | TRAM_SPACE | PARKING_OR_PULL_IN | Queue; left is grassed tram reservation, not a shown ordinary lane. Right pull-in/parking context is not confidently another through lane; upright straight-ahead sign is visible but no readable ego pavement arrow. |
| countscen1.9 | 2 | 2 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Visible red signals and adjacent queued car. Ego still moves; action phase must be policy-defined. The front car occludes the ego lane arrow. |
| countscen1.13 | 1 | 1 | U | TRAM_SPACE | PARKING_CYCLE_EDGE | Red signal plus crossing VRUs: preserve both semantic cues. No ordinary bypass lane shown; pavement direction arrow is not readable. |
| countscen1.19 | U | U | S / R | ADJACENT_SAME_DIRECTION_WITH_TRAM_OR_BUS_SPACE_FARTHER_LEFT | PARKING_CYCLE_EDGE | At least two arrow-marked approach motor lanes are visible; possible shared/restricted bus/tram space farther left makes exact inclusive count uncertain. Ego is rightmost visible regular lane; S|R is clear. Queue approach, not a demonstrated open alternative. |
| countscen1.24.1 | 2 | 1 | L | BARRIER_OR_ISLAND | ADJACENT_SAME_DIRECTION | Ego left-turn hook is partly visible beneath the car; neighbouring right lane is S|R. Visible red signal; planned route must not be inferred from lane marking. |
| countscen1.27 | 2 | 2 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Red-signal queue and cyclists on the right. Ego arrow mostly occluded; tram space is farther left beyond the adjacent motor lane. |
| countscen1.30 | 3 | 3 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Red-signal queue. Adjacent lane S and far-left turn marking distinguish lane geometry; ego arrow is occluded. |
| countscen2.1 | 3 | 3 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Red-signal queue; at least two parallel occupied lanes plus left-turn approach are distinguishable despite raindrops. Ego arrow is hidden; do not substitute a memorized route. |
| countscen3.3 | 2 | 1 | U | BARRIER | BUS_MARKED_LANE | Queue on a curved approach: ordinary ego lane and parallel BUS-marked lane to right. Count includes the marked bus lane, without claiming ego legal eligibility. No pavement turn arrow readable. |
| countscen3.7 | 2 | 2 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Occupied parallel lanes and signal-context queue. Tram tracks are farther left; do not count them as an available ordinary lane. Ego arrow is not readable. |
| countscen3.10 | U | U | U | PARKING_OR_UNCERTAIN_MOTOR_SPACE | OCCUPIED_MOTOR_OR_CURBSIDE_SPACE | Queue context. Parallel occupied right-side vehicle space and left parked row are clear, but this frame alone does not confidently settle exact through-lane count versus curbside occupation. Do not turn its visible width into an empty candidate. |
| countscen3.15 | U | U | U | PARKING_OR_UNCERTAIN_MOTOR_SPACE | OCCUPIED_MOTOR_OR_CURBSIDE_SPACE | Queue/line of vehicles; no clear signal cause. Two lines of vehicles do not alone prove two eligible through lanes; exact count and index remain provisional. No visible turn arrow. |
| scen5.1 | 2 | 2 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Stopped truck near kerb with forward occlusion. A dashed boundary separates a same-approach lane immediately left; double centre markings and opposite-facing bus lie farther left. Cause/legality/rear gap remain unknown; left topology is a potential candidate, not proof of clear passing. |
| scene2.1 | 2 | 2 | U | ADJACENT_SAME_DIRECTION | PARKING_CYCLE_EDGE | Local blue-light/person activity. A same-approach lane immediately left is distinguishable before the centre division. JSON moving left actor prevents NO_OBJECTS_IN_WAY; front image cannot establish a rear gap. Candidate topology is more informative than claiming all side space unknown. |

## Structured evidence that changes the lane reading

- `scene2.1`: CAR O1 is at `(forward=-0.82, left=+3.28)` m, speed approximately **9.98 m/s**. Thus the left adjacent-lane topology may be visually supported while its occupancy/interaction is unresolved. The code must distinguish `LEFT_LANE_EXISTS` from `LEFT_CLEAR` or `NO_OBJECTS_IN_THE_WAY`.
- `scen5.1`: the visible opposite-facing bus is beyond the double centre markings; it is not evidence that the **immediate** lane left of the truck is necessarily opposing. A TRUCK observation occurs at `(40.06,+6.08)` m with speed 4.59 m/s, without verified lane assignment or image association. This also does not certify a collision-free left lane.
- `countscen3.10`: right-side CAR observations at `(6.81,-3.08)` m and `(-1.72,-2.42)` m move at 1.49 and 1.71 m/s. Their presence is stronger than an empty-side claim, but JSON `lane=null` cannot complete the count or establish restrictions.
- `countscen3.15`: several right-side objects are stationary near lateral offsets −2.4 to −3.3 m; the camera does not by itself settle parked versus queuing occupancy. Neither repeated low speed nor the visual row should be converted into a fully known lane topology.

All 16 samples still have unknown structured route/left-lane fields. Visual arrows supply a **visual movement-marking fact**, not an overwrite of `route.direction`.

## Compact named fields recommended from this reinspection

Use meaningful keys resembling the user's construct, with small subobjects where they prevent ambiguity:

```json
{
  "action": "WAIT",
  "reason_code": "TRAFFIC_QUEUE",
  "num_lanes_in_same_direction": 2,
  "ego_lane_index": 2,
  "lane_arrows": ["STRAIGHT", "RIGHT"],
  "planned_route": "UNKNOWN",
  "left_space": "ADJACENT_SAME_DIRECTION",
  "right_space": "CYCLE_OR_CURBSIDE",
  "maneuver_status": "NOT_SELECTED_TRAFFIC_WAIT",
  "rejected_actions": {
    "CONTINUE_ROUTE": "TRAFFIC_WAIT",
    "CONSIDER_LANE_CHANGE_LEFT": "TRAFFIC_WAIT_PRIORITY"
  }
}
```

This snippet illustrates named semantics only; it is not a complete nine-action response and is not an assigned reference for a particular case. If all alternatives must be explained, `rejected_actions` must explicitly contain every unchosen original action key. No opaque position-dependent reason vector is needed.

Important refinements:

1. Rename the ambiguous `heading_lane` to **`lane_arrows`** or **`lane_movements`**. A lane can permit S/R while the planned route remains unknown. Do not call a marked straight/right lane compatible or incompatible with a route that was never supplied.
2. Prefer numeric `ego_lane_index` plus count over LEFT/CENTER/RIGHT only. For one lane use index 1 (or a named `SINGLE` position), rather than inventing a left/right distinction. `RIGHTMOST` can remain an optional relative visual fact when exact count is U.
3. Define whether bus/reserved lanes are included in the count. `countscen3.3` gives **2 including its BUS-marked right lane**, but only one shown ordinary lane. These are different questions; do not silently alternate between them across samples.
4. Separate **space type**, **occupancy** and **candidate selection**. A lane may exist, have actors and still be worth evaluating; missing rear-gap evidence is not a known obstacle. `maneuver_status` should identify the policy-level conclusion, with named left/right facts if necessary.
5. A rejection code such as `OTHER_LANES_ROUTE_INCOMPATIBLE` needs the planned route plus alternative-lane movements. It is not supported solely because other lanes have different arrows. In these JSONs the planned route is unknown.
6. `BIG_GAP` cannot follow from object-centre distance alone: vehicle dimensions, a reference route/horizon and an explicit threshold are needed. Avoid inventing a positive progress reason just to forbid RED_CUE with CONTINUE.
7. Red-signal/queue priority does not require falsely claiming lateral lanes are physically unusable. The correct alternative explanation may be **traffic waiting takes priority**, rather than **all other lanes are turn lanes**.

Only this report was written. No final labels, action configuration or sample files were changed.
