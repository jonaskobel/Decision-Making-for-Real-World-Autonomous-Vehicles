# Validierung

Geprüft am 20.10.2026 mit dem vorhandenen Python-Environment
`/opt/miniconda3/envs/dl/bin/python`.

## Automatisierte Tests

```bash
PYTHONPATH=src python -m unittest discover -s src/scene_pipeline/tests -v
```

**28 Tests bestanden.** Die Tests umfassen:

- echte MCAP-Serialisierung und stabile Zusammenführung zweier Dateien;
- exklusive Zeitfenster-Endegrenze und Kontext vor dem Fenster;
- fünf Sekunden Bestätigung, Abbruch, exakte Timer zwischen Nachrichten;
- Losfahren genau am Bestätigungszeitpunkt;
- wechselnde Track-IDs und fehlende/veraltete Beobachtungen;
- keine erneuten Samples ohne zuverlässige Freigabe;
- AND/OR-Verknüpfung mit gemeinsamem Anker;
- Queue-Geometrie und objektflächenbasierte Korridorprüfung;
- TF-Ketten ohne Verwendung späterer Transformationen;
- Marker-Löschung und Ablauf der Lebensdauer;
- Stillstandsdauer ohne Hochzählen duplizierter Zeitstempel;
- neue Kanäle und Trigger bis zum vollständigen Sample;
- unbekannte Koordinatenbeziehungen ohne stilles Weglassen von Objekten;
- Bildalter, zukünftige Bilder, JSON-Typen und ID-Verweise;
- JSON, echtes JPEG und beide eigenständigen Plotly-HTML-Dateien;
- nicht überschreibender Export.

Zusätzlich wurden die Python-Dateien per AST geprüft:

- keine fehlenden Funktions-/Klassendocstrings;
- keine innerhalb anderer Funktionen definierten Funktionen;
- keine Imports aus dem alten Projektstack.

## Reale Aufnahmen

Die vier in `scenes/scenes.yml` angegebenen MCAP-Dateien wurden mit den
Standardparametern vollständig verarbeitet:

| Szene | Ausgewählte verarbeitete Nachrichten | Bestätigte Samples |
|---|---:|---:|
| `scene1` | 17.707 | 1 |
| `scene2` | 16.644 | 1 |

Für beide Szenen wurde auch der Export mit Kamerabild, JSON, Manifest und
beiden Plots geprüft. Alle registrierten Standardtopics waren vorhanden.
Die Plots wurden erzeugt und strukturell geprüft; ein visueller Browsercheck
der HTML-Dateien war nicht Bestandteil dieser Prüfung.

Im `scene1`-Sample liegt das gewählte Kamerabild etwa 30 ms vor dem
Bestätigungszeitpunkt. Fehlende Kartenbeziehungen bleiben `null`.
Die gespeicherten Kandidaten wurden nicht als manuell bestätigte
Fahrentscheidung oder als Ground Truth bewertet.

## Laufzeit

Ein Profil bis zum ersten `scene2`-Sample benötigte mit aktivem Python-Profiler
etwa 5,8 Sekunden. Rund 3,8 Sekunden entfielen auf den MCAP-Lesepfad einschließlich
Decodierung, etwa 1,5 Sekunden auf die wiederholte Triggerauswertung.
Dies ist eine lokale Beobachtung, kein allgemeiner Durchsatz-Benchmark.

Vollständige Läufe wurden auch parallel auf beiden Szenen ausgeführt.
Ihre Laufzeiten eignen sich deshalb nicht als isolierter Performancevergleich.

## Grenzen

- Die Relevanzregeln sind nachvollziehbare Heuristiken mit konfigurierbaren
  Schwellen, kein vollständiger Fahrplaner.
- Der Korridor kann einer bereits ausweichenden oder verkürzten Trajektorie folgen.
- Zeitliche Konflikte werden nur bei explizit brauchbarer Ego-Trajektorienzeit
  geprüft und konservativ als mögliche Konflikte ausgegeben.
- Eine Karte, belastbare Spurwechsel-Freigaben, Bildaktivitätsklassifikation,
  3D-Box-Projektion und ein Modellanbieter sind Erweiterungen; fehlende Aussagen
  werden nicht mit erfundenen Werten ersetzt.
