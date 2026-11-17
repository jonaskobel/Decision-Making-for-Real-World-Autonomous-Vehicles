# ACTION-VARIANT integration

2026-11-15. Fix the reported `PromptBuilder.build()` failure with the new action
set. The previous artifact-only delivery deliberately left runner support out;
this change integrates the contract without migrating existing data.

## Changes and ownership

- Implementer: `prompting/loaders.py`, `prompting/formatting.py`, `validation.py`,
  `writer.py`. Validate each action set's declared object schema; bind object IDs
  only if the field exists; create/check annotations using the selected schema.
  Preserve v1's two-field minimum for existing manual annotations.
- Coordinator: `prompting/builder.py`, template registry and new v2 functions in
  the two maneuver-oriented template modules; v2 system prompt, action metadata,
  working v2 experiment config and the user's v2 configuration copy; README.
  Explicitly reject mismatched system/template combinations for v2 rather than
  silently swapping resources. Preserve v1 renderers and the baseline config.
- Test engineer: new `src/llm_pipeline/tests/` files only. Synthetic samples and
  temporary output directories; no real training/test data or model calls.
- Independent review: completed integration diff and relevant checks.

## Interfaces and acceptance

`annotation_draft(sample_id, action_set, response_schema=None)` keeps its existing
two-argument behavior; with a new-contract schema, seeds its required fields.
`ExperimentWriter.prepare_annotation` similarly accepts an optional schema and
passes it from the prepared prompt. Complete v2 references require all nine
fields; old complete v1 references may keep only the two decision fields.

All four v2 prompt presentations must build, validate the published example,
prepare/save/reload, and compare a complete synthetic reference without legacy
fields being injected. V1 prompts must retain sample-local object-ID restrictions,
and existing annotations must never be overwritten. Unknown lane hypotheses
remain mandatory. No sample relabeling, inference, acceptance-set scoring or new
quality metrics are included.
