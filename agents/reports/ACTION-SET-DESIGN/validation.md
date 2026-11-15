# Validation and scope: ACTION-SET-DESIGN

15 November 2026. This task produced a training-only design proposal and prototype
schema, not activated production behavior or completed reference labels.

## Checks actually performed

- Three partition audits cover exactly 16 + 16 + 15 = 47 training cases. Every
  original `camera.jpg` was individually viewed and every corresponding
  `sample_data.json`/`manifest.json` read. Their source and image-viewing records
  are in `training-a.md`, `training-b.md`, `training-c.md`. The coordinator also
  viewed four illustrative training images directly.
- All 47 scene/sample identities were checked against those reports and the
  new `training-inventory.csv`. Numerical motion/corridor summaries use only
  explicitly listed training directories.
- The draft retains exactly the nine original action identifiers. The existing
  `ActionSetLoader` accepts the report-directory draft structurally.
- `Draft202012Validator.check_schema` passes. All three provisional examples
  validate. The final contract has ten typed situation slots and nine complete
  action-reason slots, with exactly one SEL linked to recommendation.
- Negative checks rejected: no SEL, two SELs, wrong selected index, missing ninth
  reason, WAIT with moving ego, STOP with stopped ego, and passing-left with
  UNKNOWN path topology. After schema compaction, core examples and structural
  negative checks were rerun. These are contract checks, not semantic truth tests.
- Local Qwen3.5 tokenizer counted minified authored response text without special
  or image tokens: vector 126/123/145 versus named-action map 170/167/189.
  Action-text plus unbound pretty schema: v1 1,370 versus draft 5,317 tokens.
  No model generated these responses and no latency experiment was run.
- An independent partition analyst reviewed the early schema and identified
  primary-actor precedence, side-interaction visibility, reason precedence and
  ABSTAIN-check semantics as design gaps. The coordinator incorporated these
  points into the final draft/proposal. The attempted final independent review
  stopped at the agent's usage limit; a completed independent final-proposal
  review is not claimed. This does not change the completed image/data audits.
- `git diff --check` on this report directory passed. Active action files,
  system prompt, experiment configs and LLM pipeline have no changes from this task.

## Boundaries

No test sample image/JSON was opened in the task, no sample was written, and
no previous mixed-split exploration output was used as design input. The global
scene registry was inspected for context; no held-out case labels were derived
from it. Prior conversation already included descriptive test-set exploration,
so no claim of a historically unseen test set is made.

The proposal cannot certify physical uniqueness, semantic faithfulness, braking
safety, provider-specific structured-output support or nine-class coverage.
Draft examples are not adjudicated ground truth. Further implementation and
reference annotation are distinct work; no automatic labels were written.
