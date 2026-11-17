# Shorten the v3 model instructions

2026-11-17. The user rejects the large prompt and requests minimum token use.
Revise the existing draft, retaining its eleven-field output and strict schema.

- Main owns `semantic_maneuvers_v3.yaml`, its system prompt, the extracted local
  schema JSON, loader/formatting support, README and closure. No new version.
- Action YAML references its schema with `response_schema_file`, resolved locally
  by the loader and included in saved provenance/PreparedPrompt for validation.
  Exactly one inline or file schema source is allowed; file paths stay in the
  action directory. Inline v1/v2 contracts remain supported.
- A short `output_instructions` string replaces embedding the schema for v3.
  The JSON Schema remains available to validation and persistence. V1/v2 retain
  their original instruction rendering.
- Compress the English action text and system policy; preserve core code groups,
  forced hypotheses, planner-candidate semantics and alternative-rejection logic.
- Test engineer owns the changed v3 prompt test and a new focused loader/prompt
  test file. Independent reviewer owns only the review report.

Before snapshot: `/tmp/action-v3-before-shortening.json` contains the exact prior
schema, instructions and four synthetic prompts. Measure with the cached local
Qwen tokenizer, no weights or model call. Target a large actual prompt reduction,
not merely fewer file lines. Source samples and the test split stay untouched.
