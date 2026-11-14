# Umsetzung T-001

12. November 2026 · Rolle `implementer` · Modus `implement`.
Basis: HEAD `54c81061b569190233eba1fd9b66ee2bd8e1dfdf`; Produktivdateien waren
zu Beginn dieser Teilaufgabe unverändert. Vorhandene fremde Änderungen erhalten.
Auftrag: [T-001](../../../projects/T-001.md), vor Umsetzung gelesene
[Bestandsanalyse](change-report.md).

## Ergebnis

- [ScenePipeline](../../../../src/scene_pipeline/pipeline.py) bietet
  `sample_at(source, *, timestamp_ns: int, config_path=None) -> LLMSample | None`.
  Strikter nichtnegativer Python-Integer; unzulässige Typen einschließlich
  `bool`, leere Auswahl und Ziele außerhalb des geschlossenen ausgewählten
  Empfangszeitbereichs ergeben `ValueError`.
- Ein lokales Arbeitsobjekt der bestehenden Klasse nutzt die gleiche Registry,
  Triggerverdrahtung, MapProvider und Ploteinstellung mit einer Konfigurationskopie
  ohne `TimeFrame`-Grenzen. Der ursprüngliche Replayzustand bleibt erhalten.
  Gemeinsame Aufnahmevorbereitung bleibt auch für `iter_samples()` zuständig.
- Der Replay konsumiert den gesamten Präfix bis einschließlich Zielzeit, ohne
  Triggerauswertung. Die erste spätere Nachricht dient nur als Bereichsnachweis.
  `_consume()` gibt die einmal extrahierten Updates zurück; der Triggerpfad
  leitet daraus unverändert seine Kanalnamenmenge ab.
- [SceneWindow](../../../../src/scene_pipeline/types.py) erlaubt `event=None`.
  Die Historie und statischer Kontext werden aus dem vollständigen Präfix
  aufgebaut; zusätzliche Plotupdates beginnen erst bei Ziel minus konfigurierter
  Beobachtungsdauer, begrenzt durch den Streamanfang.
- [Analyzer](../../../../src/scene_pipeline/analysis/ego_path.py) behandelt ein
  fehlendes Event als leere Ankerliste, verwendet sonst dieselbe Relevanzauswahl.
- [SampleBuilder](../../../../src/scene_pipeline/output/sample.py) kennzeichnet
  eventlose Samples mit `sampling_mode="timestamp"`, Anfragezeit und
  Beobachtungsbeginn. Trigger-/Bestätigungszeit und Gruppe bleiben `None`,
  Anker/Evidenz leer. Timestamp-IDs berücksichtigen den Modus. Die bisherigen
  Trigger-Identitätseingaben und Trigger-Manifestwerte bleiben unverändert.
- [Plotter](../../../../src/scene_pipeline/output/plots.py) bezeichnet den
  Ego-Bezug allgemein als Entscheidungszeitpunkt.

Keine neue Implementierungsklasse, Konfigurationsklasse oder Abhängigkeit.
Keine Abweichung vom vereinbarten Fachumfang. README und Tests liegen in den
separaten Zuständigkeiten des Koordinators bzw. Testagenten.

## Tatsächlich ausgeführte Prüfungen

```bash
git diff --check
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_pipeline scene_pipeline.tests.test_event_output scene_pipeline.tests.test_plots -v
```

`git diff --check`: erfolgreich. Die drei Testmodule: 26 Tests erfolgreich.
Neue unabhängige Timestamp-Tests und integrierte Gesamtergebnisse folgen im
[Validierungsbericht](validation.md); dieses Teilresultat ersetzt kein Review.

## Grenzen

Erneuter Präfix-Replay kann bei langen Aufnahmen Laufzeit kosten. Geteilte
benutzerdefinierte zustandsbehaftete Extraktoren/Provider müssen wiederholte
Replays unterstützen. Die bestehende Frische-/Kameraauswahl bleibt maßgeblich;
fehlende erforderliche Kamera liefert `None`. Kein LLM-Aufruf, Export, Training
oder Realaufnahme-End-to-End-Lauf wurde durch diesen Implementierer ausgeführt.
Der Koordinator hat bereits einen unabhängigen Ausgangsfehler im bestehenden
Konfigurationstest (`example.yml` fehlt) gemeldet; diese fremde Baustelle wurde
hier nicht verändert.
