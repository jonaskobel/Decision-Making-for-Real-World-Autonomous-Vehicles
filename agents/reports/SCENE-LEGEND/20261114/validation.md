# Validation and closure

14.11.2026. Implemented a final legend-only configuration pass in ScenePlotter.
Each requested category appears once, repeated geometry/predictions share a legend
group, raw Track/current fallback IDs are excluded, and O1..OX remain individually
listed. Region dimensions remain configuration-derived. Optional auxiliary
uncertainty/fallback traces stay drawn; their evidence remains in object hover,
uncertainty annotation and the explicit fallback corridor label. Traffic legend
is Ampel while chart text still identifies the point as a planner reference.

## Actual checks

Executed:
```
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_plots scene_pipeline.tests.test_event_output scene_pipeline.tests.test_pipeline -v
```
All28tests passed, including the two newly added plot behavior cases. After the
final allowed-category and cache refinements, reran only the affected plot tests
(success). Tests cover repeated lane/intersection geometry and predictions,
unchanged trace coordinates/colors/analysis selection, all/relevant modes,
individual O IDs, retained but unlisted past tracks and unmapped current objects.

Independent reviewer compared new figures to the original gitHEAD renderer in
both modes: only legend properties and intended traffic legend name differ;
coordinates, styles, hover data, trace count, annotations and layout unchanged.
No JSON/sample facts or analysis code changed. See review.md.

## Notebook display and existing in-memory figures

Updated only show-plots output data in dev_demo2/dev_demo3, preserving every
existing trace and all unrelated cells/metadata. Embedded Plotly data were parsed
and patched without regenerating analysis. Added a short module reload and
configure_legend call to the existing display cell, so rerunning that cell also
updates old in-memory sample.plots without ROS replay or kernel restart.

Verified exact display source with actual Plotly cached figures and mocked show():
geometry, legacy traffic text and O1 remain, category duplicates and Track entries
are hidden. A review found previously hidden cached traffic entries could remain
hidden after normalization. Fixed both old and already-normalized Ampel names to
restore eligibility before dedup. Independently verified one Ampel entry, unchanged
planner-reference chart text, unrelated unnamed markers still hidden, and repeated
formatter application gives identical Figure JSON.

## Concrete scene from the user's screenshot

Located the actual opened Safari plot:
`samples/countscen1/countscen1.2.1/20261114T213905_350496Z_2e257b9c/sample_533b83aeb1bbc9b6/scene_all.html`.
Created new non-overwriting copies beside its original exports:
- scene_all_compact_legend.html:76→21legend entries; all85traces retained.
- scene_relevant_compact_legend.html:67→21legend entries; all76traces retained.

The21entries are exactly the requested categories plus O1..O9. Original exported
HTMLs remain unchanged; paths and counts are in actual-export-results.json.
All geometry/style/hover fields were compared before/after, excluding only legend
properties and traffic name. Notebook cached figure results are recorded in
notebook-preview-results*.json.

Actual visual QA performed by the primary agent with native Safari/CUA: opened
`/private/tmp/scene_legend_actual_preview.html`, checked accessibility state and
screenshot. Legend is compact in two rows at the desktop width; lane geometry,
intersection geometry and object predictions each occur once; O1..O9 and other
requested categories remain. No duplicate Track labels. No changes to unrelated
user edits in scenes/scenes.yml or profile_03.yml. git diff --check passes.

Final targeted run after adding the reviewer-found cached-Ampel regression:
**all6plot tests pass**. It covers old-name-only, new-name-only and duplicate
previously hidden traffic traces, exact single legend entry, preserved planner
text/coordinates, unnamed marker exclusion and idempotence.

## English plot labels, 14.11.2026

Translated production scene titles, axes, category labels, planner-reference text,
uncertainty/fallback annotations and hover labels into English. Added a small
legacy-label translator called by configure_legend so old cached figures are
translated by rerunning the existing notebook display cell. Hidden duplicate
legendgroup names are translated too, preserving group toggling. Object IDs,
analysis reason codes, positions, colors and selection remain unchanged.

Updated both stored spatial outputs in each notebook and the two mutable compact-
legend copies created by this session. Original historical scene_all/relevant
exports remain unchanged. Verified all trace geometry/style fields are equal
before/after excluding only display text/legend fields. German renderer labels
are absent from the resulting Figure JSON. Details: english-preview-results.json.

The7updatedplot tests pass, including a cached mixed-German/English regression
for names/text/hover/titleaxes/annotation translation, grouping and idempotence.
Independent reviewer verified that translating the prior renderer's rich figures
produces exact same Figure JSON as the new English renderer, in both plot modes.

Actual primary-agent visual QA via native Safari/CUA:
/private/tmp/scene_legend_english_preview.html. Accessibility state and screenshot
show English Full scene title, Forward/Left axes, planner-reference label, and
all21compactlegend entries including O1..O9, without duplicate categories.
Both notebook display cells continue to reload/apply the formatter without
requiring bag replay. No inference, sample JSON or unrelated cells changed.
