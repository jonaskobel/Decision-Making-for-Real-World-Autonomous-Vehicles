# T-001: unabhängige Verhaltenstests

12. November 2026 · Rolle `test_engineer` · Modus `implement`.
Basis: `54c81061b569190233eba1fd9b66ee2bd8e1dfdf` mit vorbestehenden
Nutzeränderungen; geprüft wurde der uncommittete T-001-Produktivstand dieses Laufs.
Auftrag: [T-001](../../../projects/T-001.md), fachlicher Vertrag:
[Timestamp-Plan](../../../projects/TIMESTAMP_SAMPLING_PLAN.md).

## Ergebnis

Die [14 neuen Verhaltenstests](../../../../src/scene_pipeline/tests/test_timestamp_sampling.py)
bestehen. Der vollständige ScenePipeline-Lauf führt 54 Tests aus: 53 bestehen,
ein bereits vor T-001 beobachteter Konfigurationstest scheitert wegen einer
fehlenden Bestandsdatei. Es wurde kein Produktivcode durch den Testagenten geändert.

## Geprüftes Verhalten

- Sample trotz bewegtem Fahrzeug und damit nicht erfülltem ursprünglichem Trigger;
  ehrliche Timestamp-Provenienz ohne Triggeranker oder Bestätigungszeit.
- Exakte große Integer-Nanosekundenzeit zwischen Nachrichten, ohne Rundung oder
  Interpolation; einmalige Extraktion aller zulässigen Nachrichten.
- Alle Kanalnachrichten und Kamera exakt am Zielzeitpunkt; spätere Zustandsdaten
  erscheinen weder im JSON noch in den Plotly-Objektpositionen.
- Fehlende, veraltete, später empfangene und mit zukünftiger Quellzeit versehene
  Pflichtkamera führen zu `None`; veraltete Geometrie bleibt unbekannt.
- Neutraler Replay-Zeitrahmen ohne Mutation der ursprünglichen Konfiguration;
  inklusive erste/letzte ausgewählte Nachricht; fremde Topics erweitern den
  Zeitraum nicht; leerer Stream und ungültige Zeitangaben führen zu `ValueError`.
- Echte YAML-Aliasauflösung, Topic-Auswahl und Schließen des kontrollierten
  Nachrichtengenerators bei Erfolg, Bereichsfehler und Extraktionsfehler.
- Statische Transformation von vor dem Plotfenster bleibt verfügbar; acht
  Sekunden beobachtete Stillstandshistorie bleiben bei einem Sekunden-Plotfenster
  erhalten. Plotdaten enthalten nur die elf Beobachtungen dieses Rückblicks.
- Identische Aufrufe liefern identische Daten, Manifest und ID; ein anderer
  Zeitpunkt erhält eine andere ID. Der echte `SampleWriter` überschreibt nicht.
- Ein öffentlicher `iter_samples()`-Iterator wird bei seiner ersten Bestätigung
  pausiert. Der Folgeaufruf bewahrt die Identität aller Pipeline-Zustandsbehälter,
  Events, Metadaten, Zähler und Timer. Das Fortsetzen liefert dieselben mindestens
  zwei Trigger-Samples, IDs, Szenen und abschließenden Events wie der Kontrolllauf.

## Tatsächlich ausgeführte Prüfungen

Umgebung: macOS, `/opt/miniconda3/envs/dl/bin/python`, Python 3.14.6.
Das Standard-Python `/opt/miniconda3/bin/python` scheiterte beim Import bereits an
fehlendem `yaml`. Es wurden keine Pakete installiert.

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_timestamp_sampling -v
```

Ergebnis nach Korrektur zweier eigener Testfehler: **14 Tests, OK** (0,204 s).
Die erste Ausführung hatte einen falschen Testzugriff `image` statt
`image_jpeg` und eine zu strikte Path-Erwartung für macOS `/var` gegenüber
`/private/var`; beide wurden ausschließlich in der neuen Testdatei korrigiert.

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest discover -s src/scene_pipeline/tests -v
```

Ergebnis: **54 Tests, 53 erfolgreich, 1 ERROR** (0,357 s).
[ReaderTests.test_config_load_and_invalid_tick](../../../../src/scene_pipeline/tests/test_io_state.py)
versucht `src/scene_pipeline/example.yml` zu lesen; diese Datei fehlt und
`load_config()` wirft `FileNotFoundError`. Der Koordinator hatte genau diesen
Fehler bereits vor den Produktivänderungen mit 40 Bestandstests nachgewiesen.
Keine fachfremde Reparatur oder Unterdrückung dieses Tests vorgenommen.

## Grenzen

Die Timestamp-Einstiege nutzen einen kontrollierten `BagReader` mit echten
Analyse-, Kamera-, Plot- und Writer-Komponenten. Sie prüfen Cursor-/Close-Verhalten,
ersetzen aber keinen Timestamp-Lauf mit realer ROS-/MCAP-Aufnahme. Die vorhandene
Regression für echte kleine MCAP-Dateien wurde im Gesamtpaket erfolgreich
ausgeführt. Keine visuelle Browserprüfung, kein LLM-Aufruf, kein Online-Regelkreis
und keine Laufzeitmessung mit realen Aufnahmen. Die Isolation beliebiger eigener
zustandsbehafteter Registry-/MapProvider-Plugins wird nicht behauptet.
