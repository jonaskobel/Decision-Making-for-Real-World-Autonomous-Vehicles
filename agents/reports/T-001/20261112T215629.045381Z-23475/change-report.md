# Änderungsbericht: T-001

12. November 2026 · Rolle `code_analyst` · Modus des Gesamtauftrags: `implement`.
Untersuchter Ausgangsstand: HEAD `54c81061b569190233eba1fd9b66ee2bd8e1dfdf`.
Beim Lesen waren Produktivcode und Tests unverändert; vorhandene Nutzeränderungen
betrafen `.gitignore`, die entfernte Rootdatei `CODING_PRINCIPLES.md`, `README.md`
und unversionierte `.codex/`, `AGENTS.md`, `agents/`. Keine davon zurückgesetzt.
Auftrag: [T-001](../../../projects/T-001.md),
fachlicher Entwurf: [Timestamp-Plan](../../../projects/TIMESTAMP_SAMPLING_PLAN.md).

## Ergebnis vorweg

Der vorgeschlagene kleine Erweiterungsweg passt zum realen Code: ein isoliertes
Arbeitsobjekt derselben `ScenePipeline` mit neutralem `TimeFrame`, ein Replay bis
zum inklusiven Ziel und ein eventloses `SceneWindow`. Analyse, Kameraauswahl,
Summary, Plotter und Writer weiterverwenden; keine neue Implementierungsklasse.

## Belegtes Ist-Verhalten

- [pipeline.py](../../../../src/scene_pipeline/pipeline.py), `iter_samples()`
  (Ausgangsstand Zeilen 89–110), bereitet Quelle, Reader, Topics und Metadaten vor.
  `iter_from_messages()` setzt dieselbe Instanz zurück und bewertet gebündelte
  Empfangszeiten. `_reset()` ersetzt Zustand, Historie, Fenster, Episoden,
  Kamera und Timer: ein erneuter Aufruf auf derselben Instanz würde einen
  pausierten Iterator beschädigen.
- `_consume()` (Zeilen 169–192) extrahiert einmal und verteilt Updates an Store,
  Historie und Fenster. Seine Rückgabe wird nur im Triggerpfad in eine Menge
  geänderter Kanalnamen übernommen; der direkte bestehende Test ignoriert sie.
- [SceneWindow](../../../../src/scene_pipeline/types.py) verlangt bisher ein
  Event. Direkte Eventzugriffe außerhalb des Triggerpfads gibt es nur in
  [EgoPathAnalyzer.analyze()](../../../../src/scene_pipeline/analysis/ego_path.py)
  für Anker und in [SampleBuilder.build()](../../../../src/scene_pipeline/output/sample.py)
  für Identität und Manifest. Der Builder hasht Quellenstatistik, `end_ns`,
  `event.key`, Konfiguration und Triggerverdrahtung. Diese Triggeridentität
  muss exakt erhalten bleiben.
- [BagReader.iter_messages()](../../../../src/scene_pipeline/io/bag_reader.py)
  liefert chronologisch sortierte, selektierte Topics und schließt Dateien beim
  Schließen seines Generators. Das konfigurierte Ende ist exklusiv. Es eignet
  sich daher nicht unmittelbar als inklusive Timestamp-Schranke.
- [StateStore.snapshot()](../../../../src/scene_pipeline/state/store.py)
  filtert bereits konsumierte normale Kanäle nicht nach einem älteren Ziel.
  Die erste Nachricht nach dem Ziel darf deshalb niemals konsumiert werden.
- [TrackHistory](../../../../src/scene_pipeline/state/history.py) baut begrenzte
  Bewegungshistorien auf; [CameraBuffer.select()](../../../../src/scene_pipeline/io/camera.py)
  prüft Aufnahme- und Quellalter sowie Zukunftsausschluss. Diese Regeln erhalten.
- [SummaryBuilder](../../../../src/scene_pipeline/output/summary.py) setzt
  `decision_time_ns` bereits aus `window.end_ns`. Plot-Historie konsumiert
  `window.updates`; die Achse erwähnt bisher eine Bestätigung.
- [test_pipeline.py](../../../../src/scene_pipeline/tests/test_pipeline.py)
  enthält Regressionen für Bestätigung, Abbruch am exakten Zeitpunkt,
  Kamerafrische, Aufwärmhistorie und nicht überschreibenden Export.

## Geplanter Vertrag und Änderungen

`sample_at(source, *, timestamp_ns: int, config_path=None) -> LLMSample | None`:
explizite ganzzahlige Empfangs-/Replayzeit in Nanosekunden, ohne Rundung oder
Interpolation. Alle Nachrichten `<= timestamp_ns`, einschließlich jeder Nachricht
gleicher Zeit, vor der Analyse berücksichtigen. Kein Trigger erforderlich.
Ungültiger Typ (einschließlich `bool`), leerer ausgewählter Stream oder Ziel
außerhalb seines geschlossenen Zeitbereichs: `ValueError`. Quellen- und
Extraktionsfehler explizit erhalten. Fehlende zulässige Kamera bei
`require_camera=True`: `None`. Keine Dateiausgabe.

| Bestehende Klasse / Datei | Kleinste Änderung | Zweck |
|---|---|---|
| `ScenePipeline`, `pipeline.py` | Vorbereitung teilen; lokales Arbeitsobjekt mit `replace(config, timeframe=TimeFrame())`; privates Timestamp-Replay; `_consume()` gibt Updates zurück, Triggerpfad leitet Kanalnamen ab | Isolation, einmalige Extraktion, inklusive Zeitgrenze |
| `SceneWindow`, `types.py` | `event: EpisodeEvent \| None = None`; Vertrag verallgemeinern | Entscheidung ohne erfundene Episode |
| `EgoPathAnalyzer`, `analysis/ego_path.py` | Fehlendes Event erzeugt leere Ankerliste | Aktuelle Relevanz neu bestimmen |
| `SampleBuilder`, `output/sample.py` | Eventlose Identität und Timestamp-Manifest; Triggerzweig unverändert | Ehrliche Provenienz und stabile bestehende IDs |
| `ScenePlotter`, `output/plots.py` | Achse auf Entscheidungszeitpunkt beziehen | Kein Bestätigungsclaim bei Timestamp-Sample |

Timestamp-Manifest: `sampling_mode="timestamp"`, `requested_time_ns` und
`observation_start_ns` als Nanosekundenstrings, Trigger-/Bestätigungszeit und
Triggergruppe `None`, leere Anker und Evidenz. Timestamp-ID berücksichtigt Modus,
Ziel, Quelle und wirksame Konfiguration. `object_id_map` bleibt samplelokal.
Plot-Rückblick beginnt bei `max(stream_start, target - observation_duration)`;
frühere Nachrichten weiterhin zum Aufbau von statischem Kontext und Historie
einlesen, nur zusätzliche Plotupdates zeitlich begrenzen.

## Alternativen und Entscheidung

Direktes Zurücksetzen des laufenden Objekts verletzt Iteratorisolation. Ein neuer
SnapshotBuilder oder Replaycache wäre größer und brächte zusätzliche Lebensdauer-
und Cursorregeln. Lokales Arbeitsobjekt ist die vorhandene, begrenzte Lösung.
Registry, Triggergruppen und MapProvider werden wiederverwendet: Standarddienste
sind hierfür geeignet; vollständige Isolation beliebiger benutzerdefinierter
zustandsbehafteter Dienste wird nicht zugesagt. Readerpräfix erneut einzulesen
kostet Laufzeit, vermeidet aber neue Cacheinfrastruktur.

## Prüfumfang

Neue Verhaltenstests über öffentlichen Einstieg mit kontrolliertem Reader:
falscher Trigger bei aktuellem bewegtem Objekt; Ziel zwischen Nachrichten;
mehrere Nachrichten und Kamera exakt am Ziel; abweichende Zukunftsdaten ohne
Einfluss; frische/fehlende/alte Kamera; Streamanfang/-ende und leere Auswahl;
ungültige Zeittypen; neutrale lokale TimeFrame-Kopie; lange Historie und statischer
Kontext vor Plotbeginn; deterministische ID und ehrliches eventloses Manifest;
Readerabschluss bei Erfolg, `None` und Fehler; pausierten Triggeriterator mit
Kontrolllauf vergleichen. Bestehende Trigger-ID-Berechnung explizit absichern.

Relevante Regression: `PYTHONPATH=src python -m unittest discover -s src/scene_pipeline/tests -v`.
Dieser Analyseauftrag führte noch keine Tests aus und verändert keinen Code.

## Offene Fragen und Implementierungsstatus

Keine wesentliche Scopeentscheidung offen. Umsetzung ist bereits ausdrücklich
beauftragt; der Gesamtauftrag setzt nach diesem Bericht mit Implementierung,
realen Tests und unabhängiger Diffprüfung fort. Diese Analyse ist kein Nachweis
einer bereits vorhandenen oder erfolgreichen Implementierung.
