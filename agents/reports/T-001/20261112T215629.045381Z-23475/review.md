# Unabhängiges Review: T-001

12. November 2026 · Agent `review` / registrierte Rolle `reviewer`.
Basis: HEAD `54c81061b569190233eba1fd9b66ee2bd8e1dfdf` gegen den aktuellen
T-001-Arbeitsdiff. Auftrag: [T-001](../../../projects/T-001.md),
Vertrag: [Änderungsbericht](change-report.md).

## Ergebnis

Keine relevanten Findings im geprüften Umfang. Kein Produktivcode, keine Tests
und keine Taskdateien durch diesen Reviewer verändert.

## Tatsächlich geprüfter Diff und Verträge

- [pipeline.py](../../../../src/scene_pipeline/pipeline.py), `sample_at()` und
  `_window_at()` (Zeilen 100–191): separate Zustandscontainer und neutrale
  `TimeFrame`-Kopie; explizite Zielzeit ohne Rundung; alle Empfangszeiten bis
  einschließlich Ziel konsumiert; erste spätere Nachricht ausschließlich
  Bereichsnachweis. Leere und außerhalb liegende Ziele werden abgewiesen.
  `closing` umfasst Replay, Analyse und Builder und schließt auch bei `None`
  oder Fehler. Keine Triggerbewertung im Timestamp-Pfad, kein Dateiexport.
- Gemeinsame Aufnahmevorbereitung und geänderte `_consume()`-Rückgabe gegen
  ursprünglichen Triggeraufrufer geprüft. Geänderte Kanalnamen werden weiterhin
  aus denselben einmal extrahierten Updates ermittelt.
- [types.py](../../../../src/scene_pipeline/types.py), `SceneWindow`, und
  [ego_path.py](../../../../src/scene_pipeline/analysis/ego_path.py),
  `EgoPathAnalyzer.analyze()`: `event=None` ist zulässig und ergibt keine
  Triggeranker; übrige Relevanzauswahl bleibt erhalten.
- [sample.py](../../../../src/scene_pipeline/output/sample.py),
  `SampleBuilder.build()` (Zeilen 58–108): Timestamp-Identität ist durch Modus
  getrennt; Manifest nennt angefragte Zeit und Plotfensterbeginn und erfindet
  keine Bestätigung. Für echte Events bleiben die ursprünglichen Identity-Keys
  und Werte `sources`, `time`, `event`, `config`, `wiring` sowie die
  Hashserialisierung unverändert. Trigger-Manifeste behalten ihre Felder/Werte.
- [plots.py](../../../../src/scene_pipeline/output/plots.py) und
  [README.md](../../../../src/scene_pipeline/README.md): Achsentext beschreibt
  Entscheidungszeit statt Bestätigung. Dokumentierter Aufruf, Zeit-/None-/Fehler-
  vertrag und Grenzen stimmen mit der Implementierung überein.
- [Neue Verhaltenstests](../../../../src/scene_pipeline/tests/test_timestamp_sampling.py)
  vollständig gelesen: öffentlicher Einstieg, Aliasauflösung, inklusive
  Bounds/Gleichzeitigkeit, Nanosekunden bei großer Epochzeit, Zukunftsausschluss
  in Zustand/Kamera/Plots, Frische/Unbekanntes, vollständige Historie und frühe
  statische TF, Ressourcenabschluss, Determinismus/Nichtüberschreiben sowie
  pausierter öffentlicher Triggeriterator mit zwei echten Bestätigungen.
  Der Iteratorvergleich prüft auch Objektidentität der Zustandscontainer,
  Ereignisse, Metadaten, Zähler und Timer vor/nach dem Zwischenaufruf.

Relevante Aufrufer und Dienste zusätzlich gelesen: `BagReader`, `WindowBuffer`,
`StateStore`, `TrackHistory`, `CameraBuffer`, Registry, Summary-/Datenbuilder und
Plot-Historie. Vorhandene Nutzeränderungen außerhalb T-001 wurden vom Reviewdiff
getrennt behandelt; kein Finding gegen diese Änderungen erhoben.

## Eigene Prüfungen

In der vorhandenen `dl`-Umgebung tatsächlich ausgeführt:

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_pipeline scene_pipeline.tests.test_event_output scene_pipeline.tests.test_plots -v
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest scene_pipeline.tests.test_timestamp_sampling -v
git diff --check
```

Ergebnis: 26 bestehende relevante Regressionen und 14 neue Verhaltenstests
erfolgreich; Diffprüfung ohne Fehler.

Zusätzlicher Python-Differenzlauf per Shell-Heredoc: originale `ScenePipeline`
und `SampleBuilder` mit `git show <Basis>:<Datei>` gelesen und ausschließlich
im Speicher geladen. Beide alten Klassen und die aktuellen Klassen verarbeiteten
mit gleicher Konfiguration/Quelle die Fixture `recording(8)`. Tatsächliche
Assertions bestätigten jeweils genau ein Sample und identische Sample-ID,
Scene, vollständiges Manifest und Ereignisprotokoll. Ausgabe:
`HEAD/current trigger replay: identical sample ID, scene, manifest and events`.
Keine Dateien für diesen Vergleich geschrieben, außer temporärer Provenienzdatei
im automatisch bereinigten `TemporaryDirectory`.

## Grenzen und Nachprüfung

Die neue Schnittstelle wurde mit kontrolliertem Reader und echter Extraktion
synthetischer Updates, Analyse, Kamera, Plotly-Figures und Writer geprüft;
kein neuer Test an einer realen ROS-/MCAP-Aufnahme und keine visuelle Browser-QA.
Kein LLM-Lauf und keine Laufzeitmessung. Der vollständige Discovery-Lauf hat
laut separat dokumentiertem Ausgangstest bereits einen Fehler wegen fehlender
`src/scene_pipeline/example.yml`; dieser Bericht behauptet keinen vollständig
grünen Discovery-Lauf.

Geteilte benutzerdefinierte zustandsbehaftete Extraktoren/Provider sind explizit
außerhalb einer vollständigen Isolationszusage. Der Präfix wird erneut gelesen;
Performanceoptimierungen gehören nicht zu diesem Auftrag. Beides ist im
API-Docstring und README dokumentiert. Keine Findings zu korrigieren, daher
keine Findings-Nachprüfung erforderlich.
