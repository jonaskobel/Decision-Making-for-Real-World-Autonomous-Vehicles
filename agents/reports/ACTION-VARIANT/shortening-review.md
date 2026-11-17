# Independent review: shortened v3 instructions

2026-11-17 · scope: existing draft v3 action/system, extracted schema, loader and
formatter support, focused tests and documentation. Prior uncommitted work was
preserved; this reviewer changed this report only.

## Outcome

No remaining actionable findings. The v3 model instructions are now compact;
the full validation schema is loaded and snapshotted without being embedded in
the model prompt. There are no new output codes, version IDs or annotation fields.

## Checks of the final implementation

- `read_response_schema()` requires exactly one schema source by key presence,
  including rejection of ambiguous null-valued sources. File references must be
  nonempty strings, relative, and resolve inside the action directory. Absolute
  paths, traversal and escaping symlinks are rejected; internal symlinks work.
  Malformed JSON and invalid schema objects fail before prompt construction.
- The extracted JSON, loader-resolved schema and
  `/tmp/action-v3-before-shortening.json` schema compare **exactly equal**.
  All eleven scalar-field and conditional validation constraints are preserved.
- The loader includes the resolved schema in the action document; the builder
  snapshots and hashes it, and saved response validation does not reread the
  source file. The persistence test changes and deletes that source file after
  construction and successfully validates against the original saved contract.
- A supplied `output_instructions` must be nonempty text and is returned
  literally. V3 lists the output keys and code grammar instead of embedding the
  schema or the scene2.1 example. The example remains metadata. Inline v1/v2 and
  both existing schema-rendering fallback formats still work.
- Compact text retains forced role-specific hypotheses, intersection-only turn
  roles, STOP/WAIT motion phases, LC/PASS topology, traffic priority and left tie
  behavior. ACTOR_CHECK explicitly needs a path plus an actor and remains an
  active candidate. Missing rear/permission data alone is not a veto;
  NO_PATH_EVIDENCE requires an UNKNOWN side. Red/green cues apply to ego; signal
  color alone does not determine lane direction. The system uses an image only
  when the camera attachment flag is true.
- README/architecture documentation now describe the external validation schema
  and short instruction override, rather than claiming that v3 embeds a compact
  schema in its prompt. Current inference adapters pass prompt text/image, not
  the separately retained response schema, to the model wrappers.

The small wording clarifications above were requested during review and are
present in the final files.

## Actual validation

Ran:

```text
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest llm_pipeline.tests.test_action_contracts llm_pipeline.tests.test_action_justification llm_pipeline.tests.test_short_action_prompt -v
```

**33 tests passed** in this independent run. Coverage includes prior contracts,
v3 candidate/rejection logic, complete annotations and saved-run comparison,
short literal rendering, exactly-one-source checks, invalid file paths and JSON,
symlink containment, frozen schema provenance and schema-free model instructions.
Also ran the explicit three-way schema equality check and `git diff --check`;
both passed.

Independently recounted the before-snapshot controls and current controls with the
same cached Qwen3.5 tokenizer, special tokens disabled:

| Instructions | Tokens |
|---|---:|
| Before shortening | 4,792 |
| Current system + action + output instructions | 783 |

This is **83.66% fewer instruction tokens**. Current controls contain 2,996
characters; the action YAML has 27 lines. This is an observed tokenizer reduction,
not measured inference latency or a model-quality result.

## Limits and data handling

Shorter instructions can change model behavior; no accuracy or real inference
benchmark was performed. The unchanged schema verifies structural/conditional
consistency after generation, not truthful perception. The supported extracted
schema is self-contained with local definitions; no external reference graph is
needed for this resource. No real training/test sample, image or model weight was
opened, and no model/network call occurred. Tests used synthetic temporary data;
the token recount used the existing tokenizer cache only.
