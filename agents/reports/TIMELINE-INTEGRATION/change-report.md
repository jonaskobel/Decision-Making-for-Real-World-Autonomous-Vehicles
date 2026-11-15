# TIMELINE-INTEGRATION — Umsetzung

Auftrag: Vorhandenen Timeline-Code mit den zwei räumlichen Plots ausgeben.
Nutzerentscheidung: gesamtes Rosbag als Übersicht mit allen tatsächlich erzeugten
Sample-Zeitpunkten. Eine Übersicht pro Szenenlauf, nicht pro Sample.

## Änderungen

- Wiederverwendbare Replay-Klasse `scene_pipeline.timeline.RosbagTimelinePlotter`;
  Darstellung in `output/timeline.py`. Bestehende Reader, Registry, Zustände,
  Kontextaufbereitung und Triggergruppen wiederverwenden.
- `ScenePipeline.plot_timeline(source, timestamps, ...)` führt einmal einen
  separaten vollständigen Replay ohne Kamera, Sample-Analyse oder Sample-Export
  aus. Der ursprüngliche Sampling-Zustand und seine Zeitgrenzen bleiben erhalten.
  Der zusätzliche Lesedurchlauf ist der Preis für die vollständige Übersicht.
- `SampleWriter.write_timeline` schreibt `scene_timeline.html` im Laufordner ohne
  Überschreiben. Entrypoints sammeln nur erfolgreich erzeugte Sample-Zeitpunkte;
  no-plots/scan-only erzeugen keine Übersicht.
- Notebook-Demos verwenden Imports, zeigen die dritte Figur und liefern alle
  erzeugten Zeitpunkte nach vollständigem Durchlauf. Keine Änderung der LLM-Fakten.

## Zuständigkeit und Abnahme

Hauptagent: Produktivcode, Notebooks, Dokumentation. Testagent: neue Timeline-Tests.
Reviewer: unabhängiges Diff-Review. Existierende Änderungen bleiben erhalten.
Prüfungen: synthetische Zeit-/Modus-/Geschwindigkeitstests, Writer-Vertrag,
Erhalt des Sampling-Zustands, reale Rosbag-Übersicht und visuelle HTML-Prüfung.
