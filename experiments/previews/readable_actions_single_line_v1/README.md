# One line per object

Additional template `readable_scene_single_line_v1`, selected by
`experiments/configs/readable_actions_single_line_v1.yaml`.
Every actor occupies one complete line. Section boundaries and other section
bodies retain their existing readable layout. The trigger sentence is folded
into its actor's line. No facts, names, numerical conversions or instructions
are removed or rewritten.

- [Complete scene2.1 prompt](prompt.txt).
- [Scene facts](sample_data.txt).
- [Unchanged five-action response schema](response_schema.json).
- [Training comparisons, hashes and tokenizer snapshots](measurements.json).
- [Config](../../configs/readable_actions_single_line_v1.yaml).

Both layouts share `readable_advisor_v1` and `readable_actions_v1`; any edits to
these resources apply to both. Source SampleData and front images are unchanged.
The old `readable_scene_v1` layout and its existing preview are preserved.

For scene2.1 (`sample_37fbd455b0f1f905`, four objects):

| Raw text tokens | Measurement per line | Object per line |
|---|---:|---:|
| Qwen3.5-9B | 634 | 613 |
| Gemma-4-12B | 638 | 621 |

Across all 47 training samples / 859 objects, total text tokens decrease by
6.21% for Qwen and 4.92% for Gemma. Medians are 1,399 → 1,313 and 1,416 → 1,347,
respectively. Normalized prompt content, response schemas and image hashes
match between layouts for every training sample. The previous scene2.1 preview
still exactly matches the default renderer.

Counts use cached tokenizer files, `add_special_tokens=False`, excluding chat
wrappers and image tokens. No model inference or runtime/accuracy measurement
was performed; this is a text-layout comparison.

Run only scene2.1 from the repository root:

```bash
python runs/run_001.py \
  --sample samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/scene2.1/sample_37fbd455b0f1f905 \
  --models readable_actions_single_line_v1 \
  --n-runs 5
```

The config selects one new variant with the same two models, max_tokens=64,
temperature=0.2 and thinking disabled. Existing readable action references can
be reused because the action-set ID and schema are shared. This command was
not executed during implementation.
