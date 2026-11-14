# Execution and closure

14.11.2026. Added section8 to both dev/dev_demo2.ipynb and dev/dev_demo3.ipynb,
after the existing downstream-method table. Nine short executable cells contain
29lines including imports/configuration. Steps: SampleWriter export, SampleLoader,
PromptBuilder, ExperimentWriter.prepare, ModelRunner callback, compare_output,
write_result, review/completed marker, raw model output. Only the stale claim
that the demo stops before inference was updated in the existing downstream text;
every other prior cell and its outputs remained unchanged.

## Actual execution

Executed exact existing prerequisite cells project-setup, load-parameters,
create-one-sample and every new llm-demo code cell. Did not execute unrelated
experimental cells (including the existing incomplete sample_at(source=) cell).
Source: countscen1.2/profile_02, sample_02880123aa532b4e. Export and experiment
use unique paths, recorded in execution.json. All new cell outputs are saved
in both notebooks, including the actual final raw answer.

Local cached mlx-community/Qwen3.5-9B-MLX-4bit, compact_facts template with camera:
- Model loading18.120s; generation31.697s; complete demo57.757s.
- Generation status ok, zero failed requests, no technical error.
- JSON parses, recommendation WAIT. Schema validation false: required_checks
  contains CHECK_STOP_CAUSE, but the enum requires CHECK_STOPPING_CAUSE.
  The raw model output is preserved exactly; no automatic correction.
- Ground truth remains draft; metrics is None. No claim of semantic correctness.

Default sandbox MLX reported unavailable Metal device. After authorized automatic
review, executed offline using the same local interpreter outside the sandbox;
Metal check succeeded and actual inference completed. HF_HUB_OFFLINE=1 and
HF_HUB_DISABLE_TELEMETRY=1 enforced no model download. Execution command:

```
HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false /opt/miniconda3/envs/dl/bin/python /private/tmp/execute_notebook_llm_demo.py
```

## Verification

- All nine inserted code cells compile in both notebooks.
- Executed all actual classes/methods; output persisted for each new cell.
- response.txt, result.json raw_text and the notebook's final printed response
  are exactly equal in both copies.
- Verified completed.json status finished, lifecycle0failures and existing review.
- Verified prompt SHA-256 and frozen camera SHA-256 against provenance.
- Verified validation metrics None and draft annotation, explicit schema error.
- Compared each old notebook cell against immediate before_llm_demo snapshots:
  all original cells/outputs unchanged except the intended downstream wording.
- Independent reviewer checked source and ran a separate load-failure test using
  actual artifact classes and an explicitly failing model session, not fake LLM
  text. This covers unload, error output, draft/schema diagnostics and completion.
  Review of the actual successful inference/artifacts is recorded in review.md.

These are direct execution/artifact checks for short notebook usage cells;
no production modules or model wrappers were modified. The illustrative manual
sequence persists the collected result after ModelRunner returns. The normal
LLMPipeline performs compare/write_result inside its on_result callback, before
runner completion. ModelRunner always unloads its session in finally.

## Requested input printouts, 14.11.2026

Added three one-line print cells directly after ExperimentWriter.prepare and
before inference in both notebook copies: prompt.provenance['system_text'],
prompt.provenance['action_document']['text'], and prompt.text. Separate headings
identify system prompt, readable action definitions and complete prepared prompt;
the image remains a separate prompt.image input.

Executed those exact print statements against the actual run's frozen PreparedPrompt,
reloaded with existing load_prompt(). Saved all three stdout outputs in the
notebooks. Checked exact equality against the stored system/action text and
prompt.txt, including complete content and trailing print newline. No model rerun
or change to previous code/outputs; insertion-only comparison preserves every
existing cell. No additional tests needed for these three display statements.
