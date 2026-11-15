# Review: SAMPLE-EXPLORATION

Reviewer: unabhängiger Review-Agent, 15.11.2026. Basis: HEAD `c635588`, neue
Dateien `dev/sample_exploration.py` und
`dev/samples_profile_mvp_exploration.ipynb`. Vorhandene Nutzeränderungen außerhalb
dieser Dateien wurden nicht bewertet oder verändert.

## Ergebnis

Ein konkreter Discovery-Fehler gefunden und nach Korrektur erfolgreich
nachgeprüft. Keine verbleibenden relevanten Findings im geprüften Umfang.
Im tatsächlich vorhandenen Korpus laufen die untersuchten Notebookzellen und
die Datenabgleiche erfolgreich.

## Befund

**P2 – LLM-Snapshots werden als neue Samples gesucht.**
`dev/sample_exploration.py`, `load_dataset()`, ursprünglich Zeile 236:
Die rekursive Suche nach `sample_data.json` schließt `llm_runs` nicht aus.
`ExperimentWriter.prepare()` schreibt dort einen Snapshot mit
`source_manifest.json`, aber ohne `manifest.json`. Ein reguläres `prepare` oder
ein Modelllauf im Datensatz führt deshalb beim nächsten Explorationslauf zu
`ValueError: Cannot read JSON: …/llm_runs/run1/manifest.json`.

Reproduziert mit einer temporären Zweier-Fixture (ein echtes Trainings- und
Testsample über Datei-Symlinks, zusätzlicher Trainings-Snapshot mit
`sample_data.json` unter `llm_runs/run1`). Kleinste Korrektur: diese Teilbäume in
der Dateisuche ausschließen, analog zum bestehenden `discover_samples()` der
LLM-Pipeline. Nicht die fehlende Datei stillschweigend ignorieren.

## Tatsächliche Prüfung und Grenzen

Mit `/opt/miniconda3/envs/dl/bin/python`:

- Alle 59 realen Samples geladen: 1.489 aktuelle darstellbare Objektvorkommen,
  1.079 ausgewählt und 410 gefiltert; unabhängige direkte JSON-Zählung bestätigt
  859 Trainings- und 220 Testobjektvorkommen.
- Sektorflags gegen gespeicherte Auswahlgründe aller ausgewählten Objekte
  verglichen: keine Abweichung. 88 nicht ausgewählte Objektvorkommen im
  geometrischen Nähekreis sind aufgrund der dokumentierten Klassenbedingung
  kein nachgewiesener Filterfehler.
- Alle 15 untersuchten Missingness-Felder: 100 % unbekannt bestätigt.
- Sämtliche 18 Codezellen des anfänglichen Notebookstands sequenziell mit
  unterdrückter Anzeige ausgeführt: 22 Plotly-Figuren und 236 Prompttexte,
  lokale Texttokenzählung aktiv. Damit werden Codepfade geprüft, keine optische
  Browser-/Notebookdarstellung. Vollständige Ausgabeausführung beim Koordinator.
- Temporäre Parserfixtures: History-/Planermarker werden nicht als aktuelle
  Objekte gezählt; doppelte Objektmarker und ausführbarer Nicht-JSON-Text werden
  abgewiesen; `False` und `0` bleiben bekannte Werte.
- Bezugscode für Objektmarker, Sektor-/Näheauswahl und LLM-Snapshots gelesen.
  Kein Modell geladen, keine Sampledateien verändert.

Bewertungsgrenzen sind im Notebook angemessen benannt: HTML ist kein vollständiger
Rohdetektionsexport, Auswahlgründe sind keine Ground Truth, Texttokens sind keine
multimodalen Gesamttokens, dHash ist kein Leakage-Nachweis. Keine erfundene
Accuracy, Laufzeit oder Kollisionsrate gefunden. Die vom Koordinator bereits
angekündigte getrennte Behandlung darstellbarer Unsicherheit wird nachgeprüft.

## Nachprüfung

Die Dateisuche schließt jetzt `llm_runs` relativ zum Splitroot aus. Dieselbe
temporäre Snapshot-Fixture lädt danach genau zwei echte Samples erfolgreich;
der Snapshot wird nicht als drittes Sample gelesen.

Geänderte Notebook-Codezellen 1, 3, 5, 8 und 10 erneut ausgeführt:
darstellbare Unsicherheit bildet einen separaten Anteil im Countstack und
die Counts partitionieren die beobachteten Zentren. Der XY-Plot enthält vier
Umrisstraces für den tatsächlichen 60-m-/100°-Sektor und 30-m-Nahbereich über
zwei Splits. Beide Facetten besitzen eigene Achsenanker mit Meter-Seitenverhältnis
1:1. Keine Nachberechnung der Relevanz durch diese Darstellung.

Die Gesamt-Vollausführung mit gespeicherten Ausgaben und optische Prüfung
liegen beim Koordinator. Die Nachprüfung hier umfasst gezielt die Änderungen
seit der ersten erfolgreichen Codezellausführung.
