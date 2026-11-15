# English notebook and Notion export

Completed on 15 November 2026 following the user's request to use English and
publish the exploration plots as PNGs on `Samples - Scene Profile MVP`.

## Deliverables

- Translated all 30 notebook cells, including prose, plot labels, comments,
  displayed table headings and dynamic findings. Preserved the computations,
  technical schema names and original scene identifiers.
- Reran all 18 code cells successfully using the existing `dl` environment.
  Saved all outputs: 22 Plotly figures and 236 actual prompt texts.
- Rendered all 22 figures at 2× resolution to
  `dev/exports/samples_profile_mvp/`. Added an English README linking each PNG to
  its interpretation note. PNG integrity checks passed; total size 4,937,892 bytes,
  each below the Notion single-file limit of 20 MiB.
- Uploaded each PNG through a fresh Notion FileUpload and one multipart POST.
  Confirmed 22 successful upload responses; constructed exactly 22 corresponding
  image blocks and appended them with English notes and an interpretation summary
  to the existing page. The insertion and width update completed without warnings.
  Existing training/test child pages were preserved by using `insert_content`.
- Translated the existing training/test page scene headings, source labels,
  front-camera captions and overview terminology with targeted replacements.
- Opened the destination page using the Notion page-panel tool.

Notion destination:
https://app.notion.com/p/419789bf88f98082b9dfe24fc72f596f

## Validation and limits

`nbformat.validate` passed; all code cells have execution counts and no error
outputs. The saved notebook contains exactly 22 Plotly MIME outputs. Targeted
English-language checks and the independent review in `english-review.md` passed.
Numerical totals remain 59 samples, 1,489 drawable object occurrences, 1,079
selected and 410 excluded occurrences. Fresh English PNGs for object counts,
reason combinations and object-count/prompt-size comparison were visually checked.

The Notion write was acknowledged without warnings; it was not followed by an
unnecessary verification fetch. Existing scientific caveats remain explicit:
drawable objects are not all raw detections, selection reasons are not ground
truth, text tokens exclude chat/image tokens, similarity is not a leakage proof,
and no LLM latency or answer-quality result was invented. No pipeline or sample
files were changed.
