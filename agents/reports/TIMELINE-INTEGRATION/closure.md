# TIMELINE-INTEGRATION — Abschluss

15. November 2026. Status: done.

Der Nutzer entschied sich für eine Übersicht des gesamten Rosbags. Der bisherige
Notebook-Code ist als `scene_pipeline.timeline.RosbagTimelinePlotter` verfügbar;
`output/timeline.py` zeichnet die Daten. `ScenePipeline.plot_timeline` bietet einen
kurzen Aufruf mit gleicher Registry, Konfiguration und Triggergruppen. Die
Übersicht benötigt einen zusätzlichen vollständigen Lesedurchlauf ohne Kamera,
Sample-Analyse oder weitere Sample-Erzeugung. LLM-Fakten bleiben unverändert.

`SampleWriter.write_timeline` schreibt ohne Überschreiben im Laufordner.
CLI, run_scenes und dev/run erzeugen die Datei automatisch bei aktivierten Plots,
auch ohne bestätigtes Sample. no-plots/scan-only überspringen sie. Demo2/3 sammeln
alle tatsächlich erzeugten Zeiten, behalten das erste Sample für die restliche
LLM-Demo und zeigen/speichern die Übersicht. README und Architektur sind ergänzt.

## Tatsächliche Prüfungen

- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_timeline scene_pipeline.tests.test_timestamp_sampling scene_pipeline.tests.test_plots -q`
  — 27 Tests erfolgreich. Siehe [Testbericht](tests.md).
- Compileall der neuen/geänderten Python-Einstiege und compile() der geänderten
  Notebook-Codezellen erfolgreich. Kein vollständiger Notebook-/LLM-Lauf.
- `run_scene('scene2.1', <neues temporäres Ziel>)` — echter Rosbag-/Decoder-Lauf,
  17.707 Nachrichten, ein abgeschlossenes Sample, Kamera, beide räumlichen
  HTML-Plots, events.jsonl und scene_timeline.html; 119,6 s Gesamtlaufzeit.
- Ausgabe `/private/tmp/timeline_integration_jhhwf4e6/scene_timeline.html`:
  eingebettete Plotly-Daten geprüft, volle Dauer 44,167959377 s, 2.208
  Geschwindigkeitswerte einschließlich etwaiger Lücken, exakt der Zeitstempel
  `1781682450680247877` aus dem exportierten sample_data.json als roter Marker.
- Unabhängiges Review ohne relevante Findings; echte synthetische zweiteilige
  MCAP-Prüfung erneut erfolgreich. Siehe [Reviewprotokoll](review.md).
- `git diff --check` erfolgreich.

Die Browser-Vorschau war vor der optischen Prüfung nicht mehr erreichbar
(noWindowsAvailable/timeoutReached; browser access host unavailable).
Daher wird keine zusätzliche visuelle Prüfung dieses Exports behauptet.
Bestehende Samples wurden nicht verändert, keine Modellaufrufe durchgeführt.
