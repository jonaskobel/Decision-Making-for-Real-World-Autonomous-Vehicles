# ACTION-VARIANT integration tests

2026-11-15 · independent test engineer.

Owned changes: `src/llm_pipeline/tests/__init__.py` and
`src/llm_pipeline/tests/test_action_contracts.py`. No production, config,
annotation or sample changes made by this agent.

## Executed check

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest llm_pipeline.tests.test_action_contracts -v
```

Result: **12 tests passed**, 0.369 seconds reported by unittest (exit code 0).
The tests include additional table-driven subcases.

## Behavior covered

- Both versioned action sets load; malformed/missing/non-object/empty schema
  contracts and references to undeclared required fields are rejected.
- All four original baseline presentations continue to build. V1 sample-local
  object IDs remain constrained, including empty-selection behavior, and schema
  binding does not mutate the shared action document.
- All four configured v2 presentations build with exactly nine output fields,
  no injected legacy fields, no old passing-versus-lane-change instruction and no
  modification of source facts. V2 rejects its incompatible legacy system and
  maneuver-oriented templates explicitly.
- Actual comparison still enforces forced hypotheses, role-compatible guesses,
  single scalar codes, intersection context and absence of ABSTAIN/extra prose.
- Complete v2 references compare all nine fields; incomplete or differently
  versioned references are rejected. V1's two-field reference minimum and
  original two-argument annotation draft API remain compatible.
- Preparation creates a nine-field blank draft, saves/restores exact prepared
  prompts, image snapshots, schemas and provenance. A manually supplied synthetic
  result can be saved, reviewed and revalidated against a later complete
  reference without rerunning inference. Original run annotations stay frozen;
  duplicate runs fail rather than overwrite.
- Existing source annotation bytes/comments are preserved when preparing the
  new action set.

## Limits

Fixtures are constructed `SampleData`/`LoadedSample` objects and a generated
2×2 JPEG in temporary directories. No real training/test samples were read or
modified; no model weights were loaded, no inference or model-quality evaluation
was performed. Persistence and offline review are tested through the real writer,
run loader, comparison and revalidation functions; ROS export/loading and MLX
generation are outside this focused regression test.
