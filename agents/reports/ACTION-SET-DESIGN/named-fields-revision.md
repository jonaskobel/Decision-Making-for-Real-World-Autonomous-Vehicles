# Named-field revision based on the user's construct

Preferred direction after the user's clarification: concise named semantic
fields close to the pasted examples. The opaque rejection string and ten-slot
state vector are not recommended for this revision. Analysis only; no active
action set, prompt, reference annotation or sample was changed.

## Six output fields

```json
{
  "action": "WAIT",
  "reason": ["QUEUE", "GREEN_CUE"],
  "lanes": ["U", "U", "U"],
  "ego_lane": 3,
  "left": ["LANE", "ACTOR"],
  "right": ["CURB"]
}
```

This is an illustrative assessment based on the `countscen1.14` reinspection,
not a completed ground-truth label. It describes a three-lane approach with ego
at the right, queueing despite green visible aspects, and occupied adjacent
space. Full turn-arrow masks and planned route remain unknown.

- `action`: existing action code, e.g. CONTINUE_ROUTE rather than a new CONTINUE
  alias. A selected recommendation must have a supported reason.
- `reason`: primary decision reason first, with at most two additional decisive
  qualifiers. This preserves red-signal AND crossing cues when both matter.
  GREEN_CUE alone never justifies WAIT; QUEUE can explain WAIT despite green.
- `lanes`: permitted-turn masks for **same-approach motor lanes, left to right**.
  L/S/R mean left/straight/right; LS, SR and LSR allow combinations. U means the
  mask is unknown. Length provides the lane count. Use null if the total is not
  assessable; a known count with unreadable arrows is e.g. [U,U].
- `ego_lane`: one-based index in that list; null when not reliably known.
  Index 1 of one lane means the only lane, not a distinct LEFT/CENTER/RIGHT class.
- `planned_route` belongs in the input/reference context, L/S/R/U, rather than
  asking the model to guess it or repeat it in every response. It is not inferred
  from lane arrows. If it remains unknown, route mismatch cannot be established.
- `left`, `right`: short descriptors of the immediate side space and relevant
  limitation, typically one type plus one qualifier. They are not boolean safety
  certificates. E.g. [LANE,REAR_ACTOR], [BUS,ACCESS_U], [TRAM,U], [BARRIER].

Count physically established same-approach motor lanes, including marked bus
lanes, but classify their special-use status separately. Exclude parking, cycle
space, separately reserved tram tracks and opposing lanes from this count.
Shared tram/motor space needs evidence of actual shared use; tracks alone do not
settle the count. Never fill an occluded arrow with S by default.

This removes redundant `num_lanes_in_same_direction`, categorical `position`,
and ego `heading_lane`: count and ego permissions are derivable from lanes and
ego_lane. It replaces the long mixed `maneuver_possible` phrase with two short
side descriptions. No special single-character rejection encoding is needed.

## Small code vocabulary

Primary reasons:

| Code | Meaning / evidence needed |
| --- | --- |
| RED_EGO | Red requirement applies to ego's movement; not merely a red head somewhere in the frame. |
| QUEUE | Supported ordinary traffic queue / remain-behind context; ultimate first-vehicle stop cause need not be known. |
| CROSSING | Relevant crossing-user context; not every pedestrian anywhere in the image. |
| LOCAL_STOP | Positive evidence for a local obstruction, not truck class or a short stationary duration alone. |
| BUS_STOP | Bus-stop context; does not assert boarding, flashing or safe bypass. |
| LEAD_MOVING | Reported current movement of the relevant lead; not automatically sufficient clearance. |
| GAP_AVAILABLE | A usable current-path following gap is supported under the annotation rule, not just large center distance. |
| CAUSE_UNKNOWN | Stop/obstruction cause cannot be resolved from the permitted input. |

Optional discriminating qualifiers: RED_VISIBLE (aspect without established ego
association), GREEN_CUE, CROSSING, BLUE_LIGHT, ROADWORK. They preserve important
coexisting observations without turning every visible cue into a proven cause.
Use only codes relevant to the reference decision; this is not an object inventory.

Side-space types: LANE (adjacent same-direction motor lane), OPPOSITE, BUS,
TRAM, PARKING, CYCLE, BARRIER, CURB, U.

Side qualifiers:

| Code | Meaning / limit |
| --- | --- |
| CANDIDATE | Positive evidence supports evaluating the described path; no execution approval. |
| TURN_MISMATCH | The candidate lane's allowed movements conflict with a **known** intended route, under the specified candidate objective. |
| ACTOR | An actor is reported/visible in the side context; not automatically a collision or lane assignment. |
| REAR_ACTOR | Relevant rear-side actor reported; needs gap/interaction assessment, not a fabricated free rear gap. |
| ONCOMING | Oncoming traffic reported; distinguish it from a same-direction neighbor and from a proven timed conflict. |
| ACCESS_U | Eligibility for a reserved-use lane is unresolved; bus marking is not an ego-specific legal verdict. |
| GAP_U | The required rear/oncoming/passing gap is not established. |
| BLOCKED | A relevant path is positively obstructed; absence of map facts does not qualify. |
| U | The specific condition cannot be assessed. |

Most of these are existing training distinctions, not new action classes.
LANE versus OPPOSITE describes topology; ACTOR/GAP_U describes interaction;
CANDIDATE describes recommendation eligibility. One must not infer all three
from a single word AVAILABLE or FREE. A side may be LANE with ACTOR and still
need evaluation. Do not output NO_OBJECTS_IN_THE_WAY from a filtered list or one
front frame.

## Training cases that require the distinctions

- `countscen1.14`: green visible aspects plus a queue. WAIT/RED_EGO would be a
  wrong interpretation even if WAIT itself matched the reference.
- `countscen1.13`: red-signal cues and crossing cyclists/pedestrians coexist.
  Avoid forcing the whole observation into one exclusive cue label.
- `countscen1.4`: visible combined S/R ego-lane markings illustrate why lane
  permissions and a single planned route are different quantities. Adjacent-arrow
  interpretations remain provisional visual labels until adjudicated.
- `countscen3.2`, `countscen3.6`, `countscen3.3`: a bus-marked parallel lane can
  make the physical count two while only one ordinary lane is shown. BUS and
  ACCESS_U preserve this without inventing eligibility.
- `scene2.1`: a same-approach lane immediately left is visible, but a rear-left
  moving actor is reported in JSON. LANE and REAR_ACTOR must coexist; left exists
  is not left empty.
- `scene2.2`: marked separation and more distant oncoming traffic require careful
  immediate-neighbor interpretation. Never classify the closest left space by
  an oncoming vehicle farther across the road. The initially mistaken 1-lane /
  OPPOSITE audit was corrected: dashed immediate boundary plus farther double
  center marking support two approach lanes and ego index 2, with immediate-left
  same-approach traffic. Structured nearby-left motion and farther-left opposing
  motion corroborate this distinction without creating verified lane-ID matches.
- `scen5.1`, `scen5.2`, `scen7.1`: stopped truck/bus/coach, bus-stop context,
  track-bearing space or barriers do not automatically establish the stop cause
  or a clear, legal bypass.
- `countscen3.3`: the nearest corridor actor moves about 0.79 m/s while a farther
  actor is stationary. Distinguish LEAD_MOVING from generic stationary-obstacle
  wording; current speed alone does not establish a sufficient following gap.

All 47 training images were actually re-viewed for this follow-up, documented in
lane-review-a.md (16), lane-review-b.md (16), lane-review-c.md (15). The numeric
counts and arrow readings in those reports are provisional visual assessments,
not verified map facts. No test samples were opened.

## Consistency and evaluation

1. `reason` must support `action`. A RED_EGO requirement cannot justify normal
   CONTINUE_ROUTE; an unrelated RED_VISIBLE head can coexist with progress.
   BIG_GAP alone is insufficient: define a usable gap and preserve signal/queue
   obligations. Do not derive a bumper gap from `distance_m`.
2. Different arrows do not imply TURN_MISMATCH without a known intended route.
   All structured training route directions remain unknown; human route input
   or confirmed route information is needed before scoring this distinction.
3. Same-direction adjacent path maps to CONSIDER_LANE_CHANGE_LEFT/RIGHT; another
   passing path maps to CONSIDER_PASSING_LEFT/RIGHT. Side must agree with action.
   The pasted PASSING_RIGHT plus LEFT_LANE_SAME_DIRECTION is not a consistent pair.
4. For the user's apparent tactical task, WAIT should mean staying behind the
   traffic/obstruction without choosing a bypass, potentially including slow
   queue following. It must not falsely assert zero measured ego speed. Define
   STOP/SLOW_DOWN separately if retained, so the benchmark does not mix tactical
   choice with an arbitrary zero-speed threshold.
5. Score the action and decisive named fields separately, then jointly. A correct
   action with wrong queue/signal/topology interpretation does not count as joint
   correctness. Fields cannot prove the model's internal causal reasoning.
6. These six output fields replace the per-action output vector in the current
   recommendation. They explain the selected action and side conditions, but
   do not independently spell out all eight unchosen action reasons. If that
   earlier requirement remains strict, add named `rejected_actions` entries
   or derive only the reasons logically supported by the fields and frozen
   policy in an external evaluator; do not claim eight explicit explanations
   when only side descriptors were produced. No implementation is claimed.

The attachment has 47 rows but repeats row number 11. It is used as a construct,
not joined to sample IDs by those numbers. Use scene_id/sample_id in annotation
files, outside model output if already supplied by the caller.

The illustrative six-field JSON is valid and contains 40 minified text-content
tokens with the locally cached Qwen3.5 tokenizer. This is a count of authored
example text, not a generated response, multimodal input size or latency result.
All 47 case identities were checked against the three renewed review tables.
