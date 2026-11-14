# Ego speed strip extension

14.11.2026. Authorized implementation in the timeline cells of
`dev/dev_demo2.ipynb` and `dev/dev_demo3.ipynb`. Main agent owns notebook edits;
independent reviewer owns only review.md. Preserve all unrelated cells and edits.

Reuse the existing registry's ego.motion ChannelUpdate through a passive wrapper;
return every extracted tuple unchanged to ScenePipeline. Record receipt time,
measurement time and planar speed magnitude in m/s, consistent with TrackHistory.
No second bag pass or duplicate ROS decoding. Missing, stale, future-stamped and
non-finite observations remain gaps, never zero speed.

Add a 60 CSS px numerical speed panel above the categorical rows, bounded to
75 CSS px (nominally under 2 cm at 96 CSS px/in). Use the SAME x axis and integer
receipt-time origin. Compute y/y2 domains from independent pixel budgets so
25 px categorical row spacing remains. Sample lines span both panels. Header,
axis label and legend retain reserved space. Speed trace has no legend entry.

Verify known velocities, freshness/gaps, missing data, timeframe/reload reset,
shared time axis, numeric y2, height cap and unchanged control/trigger intervals.
Read a real scene, refresh saved outputs and visually inspect the actual chart.
