# Short action prompt: independent tests

2026-11-17 · independent test engineer.

Owned changes: the former compact-schema method in
`src/llm_pipeline/tests/test_action_justification.py`, new
`src/llm_pipeline/tests/test_short_action_prompt.py`, and this report. No other
test, source, configuration, schema, annotation or sample file was edited by
this agent. The v3 semantic positive/negative cases remain unchanged.

## Actual check

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest discover -s src/llm_pipeline/tests -v
```

Result: **33 tests passed**, unittest-reported duration **0.924 seconds**, exit
code 0. This comprises the existing 12 v1/v2 tests, 11 v3 tests (one updated for
short instructions), and 10 new focused loader/prompt tests with table-driven
subcases. No failing-test adjustments were needed.

## Covered behavior

- Exactly one inline/file schema source is required. Missing sources, both
  sources (including one null source), invalid path types and empty paths fail.
- Relative JSON schemas resolve from the action YAML directory. A symlink whose
  resolved target remains inside is accepted; absolute, escaping traversal and
  outside-symlink paths are rejected. Missing files and malformed/non-object or
  unusable schema documents fail rather than supplying a fallback contract.
- `output_instructions` is a nonempty string and is returned literally; malformed
  types and blank values fail. Existing inline schemas and their pretty/compact
  schema-rendering fallbacks still work when the override is absent.
- Every configured v3 prompt contains the short instruction and omits schema
  markers (`$defs`, `additionalProperties`). Its independent prepared schema
  remains intact: a valid candidate passes, while contradictory WAIT still
  fails. All other v3 topology, side justification, priority and hypothesis
  tests continue to pass.
- The resolved schema and relative file pointer are present in provenance; the
  action hash includes the resolved document. After the source schema is changed
  and then removed, a saved/reloaded prompt retains the original contract and
  rejects a value introduced only by the changed file.
- Combined v3 system/action/output controls are below a fixed **6000-character**
  budget, contain all eleven output field names and the core side/uncertainty
  code grammar, and omit schema internals. This check has no tokenizer dependency.
- V1/v2 output instructions retain their exact original indented JSON format,
  and their complete existing regression suite remains green.

## Scope and limits

Tests use synthetic objects and temporary local resources only. No real
training/test data was read or modified, no model was loaded or called, and no
latency or prediction-quality measurement was made. The character budget is not
a tokenizer measurement; actual before/after token measurements belong to the
coordinator's separate evidence. Unit tests do not depend on the temporary
before-shortening snapshot.
