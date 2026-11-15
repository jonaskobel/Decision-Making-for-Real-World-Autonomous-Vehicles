# BATCH-SAMPLES — Abschluss

15. November 2026. Auftrag: Skript unter dev für ein Sample pro Eintrag aus
scenes/scenes.yml; keine Prompts und keine Modellläufe. Status: done.

`dev/create_samples.py` liest alle Aliase (aktuell 62), verwendet den bestehenden
Scene-CLI-Einstieg mit `--max-samples 1` und standardmäßig profile_02.yml. Die
bestehenden Sample-Dateien und Plots einschließlich Gesamt-Timeline werden
exportiert; `--no-plots` überspringt die Plots. Kein LLM-Code wird eingebunden.
Jeder Aufruf erhält einen neuen Ordner unter samples/all_scenes; Ergebnisse
werden pro Szene in results.json fortgeschrieben. Fehlende Triggerbestätigung
wird als no_sample protokolliert, Fehler als error. Weitere Szenen werden dennoch
versucht. Exitstatus 1 zeigt an, dass nicht jede Szene ein Sample geliefert hat.

Prüfungen:
- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_batch_samples -v`
  — drei Tests erfolgreich: echte CLI/Writer/Sampling-Integration über kontrollierten
  decodierten Stream, erster Sample-Export und Reader-Schließung, keine neuen
  LLM-Imports; vollständige Alias-Schleife, Fehlerfortsetzung und Statusdatei;
  getrennte Laufordner und ungültiger Alias.
- `python dev/create_samples.py --help` erfolgreich; der Reviewer prüfte zusätzlich
  den absoluten Skriptaufruf aus /private/tmp und die betroffenen CLI-Aufrufer.
- Unabhängiges [Review](review.md) ohne relevante Findings.
- `git diff --check` erfolgreich.

Der vollständige reale Lauf über alle 62 Szenen wurde nicht gestartet: Auftrag
war das Schreiben des Skripts. Szenen ohne bestätigten Trigger oder erforderliche
Kamera liefern weiterhin kein künstlich erzwungenes Sample.
