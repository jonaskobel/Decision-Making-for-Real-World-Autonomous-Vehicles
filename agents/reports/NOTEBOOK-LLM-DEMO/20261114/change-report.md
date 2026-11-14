# Short step-by-step LLM notebook demo

14.11.2026. User authorizes adding minimal executable usage of SampleWriter,
SampleLoader, PromptBuilder and ModelRunner, explaining what happens next and
printing the actual model output. Main owns new cells in dev_demo2/3 and reports;
independent reviewer owns only review.md. Preserve all unrelated existing cells.

Use existing sample variable. Export into a unique notebook-demo sample root;
load it using SampleLoader; select compact_facts and Qwen9B from baseline YAML,
restrict experiment metadata to that one variant/model. Prepare and freeze prompt
and camera via ExperimentWriter.prepare before inference. ModelRunner callback
collects real ModelResult; returned dict is lifecycle metadata, not answer text.
Explicit post-run compare_output checks JSON/schema against optional manual GT;
ExperimentWriter persists raw text/results/validation, ReviewExporter writes a
review and completed.json records lifecycle. Final cell prints raw_text and any
technical error without inventing a response or quality score.

Execute only existing setup/config/create-sample cells plus the new demo cells;
leave unrelated experimental/incomplete cells alone. Real inference uses already
cached weights with HF_HUB_OFFLINE=1, no downloads. Verify artifact consistency,
completion status, printed output and notebook preservation. Read-only independent
review of actual source/captured result required before closing.
