# Review: BATCH-SAMPLES

Reviewer: unabhängiger Review-Agent. Datum: 15. November 2026.
Basis: tatsächlich gelesene neue Datei `dev/create_samples.py` (92 Zeilen) und
der aktuelle, bereits anderweitig veränderte CLI-/Pipeline-Stand im Arbeitsbaum.
Vorhandene Änderungen anderer Aufgaben wurden nicht als Batch-Diff behandelt.

## Ergebnis

Keine relevanten Findings im geprüften Umfang.

Das Skript liest sämtliche Aliase aus der angegebenen Szenen-YAML, validiert
eindeutige Alias-Verzeichnisnamen und ruft die bestehende Scene-CLI je Szene mit
`--max-samples 1` auf. Das Standardprofil ist `profile_02.yml`. Jeder Aufruf legt
einen neuen Ausgabeordner mit UTC-Zeitstempel und Zufallssuffix an. Szenenfehler
verhindern die Bearbeitung nachfolgender Szenen nicht; `results.json` wird nach
jeder Szene aktualisiert. Fehlende bestätigte Samples werden ausgewiesen und
führen zu einem von null verschiedenen Gesamtstatus.

Die wiederverwendete CLI exportiert nur das erste erfolgreich gebaute Sample
und schließt den Iterator anschließend. Bei aktivierten Plots erzeugt ihre
bestehende Timeline-Integration zusätzlich die vollständige Szenenübersicht;
`--no-plots` wird weitergereicht. Es bestehen keine Imports oder Aufrufe der
LLM-Pipeline, der Promptaufbereitung oder von Modell-Runnern im neuen Skript.

## Tatsächliche Prüfung und Grenzen

- Gelesen: `dev/create_samples.py`,
  `src/scene_pipeline/__main__.py`, relevante Aufrufe in
  `src/scene_pipeline/pipeline.py`, `output/writer.py`, `io/scene_loader.py`,
  `params/profile_02.yml` sowie `scenes/scenes.yml`.
- AST-Parsing mit `/opt/miniconda3/envs/dl/bin/python`: erfolgreich.
- Aufruf des Skripts über seinen absoluten Pfad mit `--help` aus
  `/private/tmp`: erfolgreich, Exitstatus 0. Import und Argumentparser
  funktionieren damit auch bei einem Arbeitsverzeichnis außerhalb des Projekts.
- Der Hauptagent besitzt die Verhaltenstests. In diesem Review wurden weder
  ein Rosbag-Batch noch Modelle gestartet und keine Produktiv-/Testdateien
  verändert. Die Parserprüfung belegt keine erfolgreiche Extraktion sämtlicher
  realer Szenen.

## Nachprüfung

Keine Findings zur Nachprüfung offen.
