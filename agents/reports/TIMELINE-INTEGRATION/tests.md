# Timeline integration validation

Date: 15 November 2026. Task: TIMELINE-INTEGRATION. Test engineer owns only
`src/scene_pipeline/tests/test_timeline.py` and this report; no production files
or central register edited. Existing user edits preserved.

## Executed

```
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_timeline -v
```

Interpreter: `/opt/miniconda3/envs/dl/bin/python`. Result: **6 tests pass**.

## Covered behavior

- Full diagnostic bounds ignore a narrower sampling timeframe and include
  before/after-window observations. Actual indexed synthetic MCAP summaries
  supply bounds; the controlled decoded reader tracks topic selection and
  closure. Required camera input is deliberately absent from selected topics.
- Raw trigger activity starts immediately, persists past an ordinary confirmation
  duration and becomes UNKNOWN when the selected data stops but other recorded
  time remains. Patches make sample building and sample analysis fail if called;
  neither is invoked. An empty actual-sample list yields no red markers, while
  explicit before/after-sampling-window nanosecond timestamps are accepted.
- MANUAL overrides REMOTE; periodic operation-state gaps do not silently imply
  autonomous source. Event-driven REMOTE persists through ordinary silence.
  Reload resets earlier mode and speed information.
- Speed is planar XY magnitude (3,4,90 gives 5 m/s), same receipt-time x axis,
  explicit gap marker and numeric y2 strip. Computed domain keeps the default
  speed strip at 60 CSS px; invalid heights/timestamp units/ranges are rejected.
  Red sample shapes span both panels and preserve a one-nanosecond offset.
- Calling ScenePipeline.plot_timeline while a sampling iterator is paused leaves
  that instance's event history, tracking records, cursor/timers and service
  identities unchanged; the sample facts remain identical and sampling resumes.
- SampleWriter.write_timeline writes a standalone run-level HTML without a sample
  manifest, rejects path traversal and preserves existing files on overwrite.
- CLI orchestration uses mocked pipeline/writer boundaries: ordinary export,
  zero samples, --max-samples, --no-plots and --scan-only. Exactly the actually
  yielded sample decision times reach one timeline write. Early-stop closes the
  sample generator, and no-plots/scan-only skip timeline IO.

## Scope limits

These are synthetic replay, renderer, writer and CLI-wiring checks. Bounds use
real MCAP serialization, but decoded message IO is controlled; they do not claim
an end-to-end ROS decoder run on a real drive. CLI tests intentionally mock the
expensive replay and do not execute the other run_scenes/dev entry points.
No optical browser inspection, GPU/model inference or new measurements from a
real Rosbag were performed by this test engineer.
