# ACTION-SET-LANE-REVISION — partition C

Analysis only, 15 November 2026. All **15/15 assigned camera images were actually
viewed again individually**, in three groups of five, and all 15 sample JSONs were
reread for route/left-lane state and ego motion. No test samples or mixed
exploration outputs were read. Only this report was written.

The user's attachment `Pasted text.txt` was read. Its numbered rows are treated as
provisional examples, not a mapping to scene IDs. In particular, the repeated
`11:` rows cannot be used as case identities or reference labels.

## Count and direction convention

For the table, `num_lanes_in_same_direction` means **all visibly established
same-approach motor-vehicle lanes**, including a physically separate BUS lane.
It excludes a cycle strip, parking bays, separate tram-only track bed and the
opposing carriageway. BUS eligibility is a separate fact; a physical count of two
does not mean two lanes are usable by the ego. If the benchmark instead wants
ordinary general-purpose lanes only, name/define that explicitly and count the
BUS cases below as one rather than silently mixing the conventions.

`ego_lane_index` is one-based from left to right within those lanes. `UNKNOWN`
means the total/index or arrow mask cannot be confidently established from this
single image. A known outer-edge position can still be noted when a numeric index
is unknown. A lane arrow describes lane permissions, **not the planned ego route**.

All 15 JSON `route.direction` values and all `route`/`left_lane` fields are null.
Consequently **none of these cases supports `TURN_MISMATCH` against a known
planned route from structured data**. A visible turn-only marking should be
recorded as that observation, rather than converted into a route-mismatch label.

## Fifteen-case visual lane audit

Sources are the exact `<scene>/<sample>/camera.jpg` and `sample_data.json` under
`samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/`.
This table is an evidence review, not final reference annotation. Values with
`UNKNOWN` deliberately avoid extrapolating beyond the visible frame.

| Scene / sample | Same-approach motor lanes | Ego index / edge | Visible ego-lane turn mask | Left alternative-space type | Right alternative-space type | Observation and limitation |
|---|---:|---|---|---|---|---|
| countscen1.2 / sample_02880123aa532b4e | 2 | 1 / leftmost | UNKNOWN | PHYSICAL_MEDIAN | SAME_APPROACH_LANE | The approach is bounded by the left island and right curb, with one visible separator to the right of ego. Red signals and stop line are visible, but no legible complete arrow mask for the ego lane. Do not claim the right lane serves another route without its own marking. |
| countscen1.5 / sample_ee9b8d60845be2ff | UNKNOWN | UNKNOWN / right edge of queued motor traffic | UNKNOWN | TRAM_TRACK_SPACE | CYCLE_STRIP | Tram tracks/road surface lie immediately left and a marked narrow bicycle-side strip is right. Whether the tram surface is a shared ordinary same-direction lane cannot be confidently established; the left-hand arrow farther ahead cannot simply become the ego lane's mask. |
| countscen1.8 / sample_a3df564055a316ed | 2 | 1 / leftmost | UNKNOWN | PHYSICAL_BARRIER | SAME_APPROACH_LANE_OCCUPIED | Left railing and right road edge bound two visible approach lanes. A second lead car occupies the right lane. Ego's arrow is partly obscured by the front vehicle; a route or full turn mask is not confidently established. |
| countscen1.12 / sample_5778687c9af70c8f | UNKNOWN | UNKNOWN / right edge of motor traffic | UNKNOWN | TRAM_TRACK_SPACE | CURB_AND_PARKING_EDGE | Shared versus segregated tram/motor lane use is not fully established. The lead queue, tram infrastructure and roadside parking are visible; none implies a verified legal, same-direction left lane. |
| countscen1.18 / sample_737dc73b1ed24e66 | UNKNOWN (at least 2 visible) | UNKNOWN / rightmost | UNKNOWN | SAME_APPROACH_LANE_OCCUPIED | CURB_EDGE | Cars/van occupy lanes left of ego and the approach continues outside the left frame. Complete count is not secure. A turn marking left of ego is visible, but the ego marking is substantially occluded; do not transfer the adjacent lane's arrow. |
| countscen1.23 / sample_e961fec5bdc404fb | UNKNOWN | UNKNOWN / right motor-traffic lane | UNKNOWN | TRAM_TRACK_OR_SHARED_LANE | CYCLE_STRIP_OCCUPIED | The left track-bearing strip has a vehicle and a visible straight-oriented marking farther ahead; shared usage and exact full lane count need annotation. A cyclist is visibly in the narrow right strip. That is not a right-side general traffic lane. |
| countscen1.26 / sample_989aa4d9ab604143 | UNKNOWN (at least 2 visible) | UNKNOWN / rightmost | UNKNOWN | SAME_APPROACH_LANE_OCCUPIED | CURB_EDGE | Left-side vehicles and a left-turn arrow are visible. The complete approach is cropped left and the ego arrow is hidden by the queued cars/glare. Visible left-turn-only evidence is not `TURN_MISMATCH` while planned route is unknown. |
| countscen1.29 / sample_e7f3c01456e55650 | 2 | 1 / leftmost | UNKNOWN | PHYSICAL_BARRIER | SAME_APPROACH_LANE_WITH_BUS | Two approach lanes are bounded by left railing and right curb; a bus occupies the right-side lane. The ego arrow is partially visible but its complete mask is not confidently readable under occlusion/glare. No BUS-only marking is legible here, so bus presence alone must not turn this into BUS_RESERVED. |
| countscen1.32 / sample_a987a21192fe2ebc | UNKNOWN (at least 2 visible) | UNKNOWN / rightmost | [R] | SAME_APPROACH_LANE_OCCUPIED | CURB_EDGE | The ego approach has a clear right-turn arrow; a car/cyclist occupies the left-side approach. Exact total count cannot be confirmed at the cropped left edge. Ego's visible R mask still does not set the missing planned route to R. |
| countscen3.2 / sample_4c059e9a3099917e | 2 including BUS (1 ordinary) | 1 / leftmost | UNKNOWN | PHYSICAL_BARRIER | BUS_MARKED_LANE | Strongest count case: one queued ordinary lane and a separate parallel BUS-marked motor lane. A lane being BUS-marked is different from a turn mismatch or a physical obstruction. Ego eligibility remains unprovided. |
| countscen3.6 / sample_ff9f20741e9b4e0e | 2 including BUS (1 ordinary) | 1 / leftmost | UNKNOWN | PHYSICAL_BARRIER | BUS_MARKED_LANE | Same observable distinction as 3.2. The queue does not justify bypassing into the reserved-marked lane merely because the visible foreground is empty. The bend of the road is not a turn-arrow mask. |
| countscen3.9 / sample_e28d4d1ecd62e3e5 | 1 | 1 / only established lane | [S] from visible straight-ahead mandatory sign; annotation should confirm applicability | SEGREGATED_TRAM_TRACK_BED | PARKING_AND_EDGE_STRIP | Grass/curb separates the tram bed left; marked parking and a narrow edge strip lie right. The blue straight-ahead sign is visible at the road edge. Neither side is demonstrated as an ordinary adjacent lane. No exact stop cause follows from the stationary van. |
| countscen3.13 / sample_b324c1c743e4c16d | UNKNOWN | UNKNOWN | UNKNOWN | PARKED_VEHICLES | PARKED_VEHICLES_AND_ROAD_SPACE | Unmarked narrow street with vehicles on both sides and a lead line. Parking columns are not lane columns. One visible line of queued cars alone does not certify one-way traffic, lane count or a safe overtaking corridor. |
| countscen4.1 / sample_9bf39a755016136b | UNKNOWN | UNKNOWN | UNKNOWN | PARKED_VEHICLES | OCCUPIED_ROAD_SPACE | A parked van is left; work vehicle and other traffic are close on the right. JSON also reports moving right-side actors, but lane assignments are null. This is side occupancy, not a verified time-aligned conflict or proof that there are exactly two same-direction lanes. |
| scen7.1 / sample_58d61bfa8fa66341 | UNKNOWN | UNKNOWN | UNKNOWN | TRAM_TRACK_SPACE_WITH_WORK_BARRIERS | PARKING | Coach ahead, tram rails left and work barriers farther left, parking right. A tram track is not automatically an opposing lane or a legal passing lane. No frame evidence establishes rear clearance, flashing indicators, bus-stop activity or a manoeuvre candidate as clear. |

The masks above intentionally contain many UNKNOWNs: lane geometry is partly
occluded, cropped or unmarked, and the saved lane facts do not resolve it. A
reference generator must preserve this rather than copying the attachment's
provisional lane counts into the scene records.

## Compact named fields close to the user's examples

Use explicit names rather than a reason vector. A small defensible shape is:

```json
{
  "action": "WAIT",
  "reason_code": "TRAFFIC_QUEUE",
  "num_lanes_in_same_direction": 2,
  "ego_lane_index": 1,
  "heading_lane": "UNKNOWN",
  "left_alternative": "PHYSICAL_BARRIER",
  "right_alternative": "BUS_MARKED_LANE"
}
```

This is an illustration of a field shape, not an assigned ground truth for a
specific case. One semantic code for the actual decisive condition is preferable
to repeating every rejected action. `position: RIGHT_LANE` may be retained for
readability, but it cannot consistently encode both "only lane" and "rightmost
of three"; a one-based index paired with a defined count avoids that ambiguity.
If exact index is unknown but right edge is known, an optional edge-position
field can state `RIGHTMOST` without inventing a count.

`maneuver_possible` should not mix topology, legality, occupancy and route
compatibility in a long enum such as
`NO_OTHER_LANES_ARE_TURN_LANES_IN_OTHER_DIRECTIONS`. Two named side fields show
the same scene more faithfully and remain short. Recommended distinct meanings:

- `PHYSICAL_BARRIER`: no drivable adjacent alternative is observed there.
- `BUS_MARKED_LANE`: physically present lane with reserved-use evidence;
  do not claim ego's exact legal eligibility is already known.
- `TRAM_TRACK_SPACE`: track-bearing area; shared/opposing/reserved status is
  not silently inferred from rails alone.
- `TURN_ONLY_LANE`: readable adjacent lane arrow. It becomes route-incompatible
  only when the requested route is known and incompatible.
- `SAME_APPROACH_LANE_OCCUPIED`: actual actors/vehicles visible in the side lane;
  this does not itself prove a timed dynamic collision.
- `UNKNOWN`: insufficient evidence to claim any more precise fact.

If the selected action is CONTINUE_ROUTE, its primary reason should describe
supported progress conditions (for example moving lead plus a verified open
current-lane segment), not `RED_CUE`. **BIG_GAP alone is insufficient**: a gap
does not invalidate a relevant red signal or establish a clear route beyond the
lead. No off-partition continuing sample was opened for this report.

## Actual checks and unchanged scope

15 individual camera files re-viewed, 15 sample JSONs reread; all planned routes
and lane-state fields confirmed unknown. Only training directories listed in
`/tmp/action-design-training-3.json` were opened. No production/action-set update,
new schema registry, automated GT label or test read was performed.
