# Compact revision — preferred proposal

**Superseded by the user's named-field clarification:** see
[named-fields-revision.md](named-fields-revision.md). The positional rejection
string below is retained only as design history.

This revision replaces the oversized ten-slot proposal as the recommended design.
It remains a draft; no active experiment, pipeline or sample was changed.

Only three response fields:

```json
{"scene":["QUEUE","GREEN_CUE"],"action":"WAIT","reject":"HAA-TTTTE"}
```

- `scene`: decisive supported situation codes. References fix the expected set;
  this is not an exhaustive object list. Include alternative-path/actor qualifiers
  when they matter to the decision. Omitted facts remain unknown/unreported.
- `action`: one of the existing nine action identifiers, unchanged.
- `reject`: nine characters in the existing action order. One `-` marks the chosen
  action; the other eight characters each explain a nonselection.

Action order: CONTINUE_ROUTE, SLOW_DOWN, STOP, WAIT, CONSIDER_LANE_CHANGE_LEFT,
CONSIDER_LANE_CHANGE_RIGHT, CONSIDER_PASSING_LEFT, CONSIDER_PASSING_RIGHT, ABSTAIN.

Reason codes: A already stopped; M ego moving; S stop required; H hold required;
T ordinary traffic-wait priority; B known constraint; U missing evidence;
P another supported objective has priority; E sufficient evidence for a decision.
Unknown is not blocked; candidate availability is not execution clearance.

The schema deliberately omits object-ID output, outstanding-check lists, confidence,
free prose and the ten-slot state vector. Consequently this compact response tests
the decisive situation and alternative assessments, not explicit object grounding
or detailed planner-check completeness. The displayed review can decode characters
into full action/reason names without asking the LLM to generate those names again.

Canonical phase/obligation rules remain necessary to distinguish WAIT, STOP and
SLOW_DOWN. Sparse or ambiguous evidence must not be turned into a false unique
physical answer. Human references remain required and are not generated here.

See `semantic_maneuvers_v2_compact_draft.yaml` and `compact-examples.json`.
Three authored illustrative responses use 21, 25 and 26 text-content tokens with
the locally cached Qwen3.5 tokenizer; these are not measured model generations.
Instructions plus the pretty-printed compact schema use 950 tokens, versus 5,317
for the earlier explanatory draft, under the same counting convention. No inference
latency or answer-quality improvement has been measured.

Validation: schema validity, unchanged action identifiers and all three examples
checked. The compact JSON Schema constrains shape/characters; the runtime validator
must also check exactly one dash and its index against `action`. Existing v1 loader
and formatter require adaptation for the three-field contract; no drop-in integration
is claimed. The retired long prototype remains as design history, not the preferred
prompt contract. This revision uses only the existing training audit; no test files
were opened or modified.
