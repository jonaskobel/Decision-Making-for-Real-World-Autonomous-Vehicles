# Compact scene-plot legend

14.11.2026. User explicitly requests spatial plot legends with one entry per
category and individual O1..OX entries. Main owns output/plots.py and reports;
test engineer owns tests/test_plots.py; independent reviewer owns review.md.
Preserve existing scenes/scenes.yml and untracked profile_03.yml changes.

Current marker/prediction/history loops add many traces with duplicate visible
legend entries. Keep every scene trace and selection; add a final small legend
configuration pass to suppress duplicate category entries, assign common groups
for legend toggling and hide per-track history labels. Hide unrequested extra
uncertainty/fallback-only entries while retaining their evidence in object hover
and the explicit fallback corridor label. Keep object entries individually;
shorten traffic legend to Ampel, retaining its planner-reference text on the plot.
No change to raw data, relevance, sample object IDs, coordinates, colors or export
JSON. Category dimensions remain configuration-derived, including corridor width.

Verify real repeated lane/intersection/prediction geometry and both plot modes,
retained history traces, individual object IDs and unchanged analysis. Run plot
and sample/pipeline checks appropriate to presentation-only change; independently
review actual diff. Refresh spatial outputs in the two notebooks while preserving
all unrelated cells and outputs; visually check actual generated legend.
