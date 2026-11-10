# Scene Pipeline

Eine eigenständige Pipeline für **ROS-Bag → bestätigtes Ereignis → LLM-Sample**.
Die Implementierung verwendet keine Module des alten Projekts.

Für neue Erweiterungen gilt der Leitfaden
[Coding Principles](../../CODING_PRINCIPLES.md). Er beschreibt Modulgrenzen,
Schnittstellen, Dokumentation, Konfiguration und die Einbindung neuer
Extraktoren und Trigger.

Die anschließende [LLM-Pipeline](../llm_pipeline/README.md) erstellt Python-
Templatevarianten, führt Modellversuche aus und exportiert Gegenüberstellungen
mit manueller Ground Truth. Ihre
[Architektur](../llm_pipeline/ARCHITEKTUR.md) ergänzt die Szenenverarbeitung.

## Ereignisprotokoll

Neue `events.jsonl`-Dateien verwenden `start_time` und `time` im Format
`2025-09-09 11:00:47.700`, mit `time_zone: "Europe/Berlin"`.
`duration_ms` ist die verstrichene Beobachtungsdauer in Millisekunden.
`outcome` ist bei Bestätigung `confirmed`, bei `cancelled`, `incomplete`
oder einem übersprungenen Sample `failed`.
`active_triggers`, `inactive_triggers` und `unknown_triggers` nennen die
Blattregeln mit ihrem Gruppenpfad und beziehen sich auf das Fahrzeug dieser
Episode. `unknown` bedeutet fehlende sichere Daten. Das Ende einer Aufnahme
kann eine Episode auch bei zuletzt aktiven Triggern als `incomplete` beenden.
Die detaillierten Messwerte stehen weiterhin in `evidence`.
Bestehende Protokolle behalten ihr bisheriges Format.

## Schnell starten

Im Repository-Stamm, mit einer Python-Umgebung ab Version 3.10:

```bash
python -m pip install -r src/scene_pipeline/requirements.txt

PYTHONPATH=src python -m scene_pipeline \
  --scene scene1 \
  --scenes scenes/scenes.yml \
  --output samples/run_001
```

Im vorhandenen `dl`-Environment sind die benötigten Pakete verfügbar:

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m scene_pipeline \
  --scene scene1 --output samples/run_001
```

In `scenes/scenes.yml` kann `paths` auch ein Ordner statt einer Dateiliste sein:

```yaml
scenes:
  - alias: countscen1.1
    paths: /Volumes/DRIVE-N-GO/rosbags/countscen1/countscen1.1
```

Alle `.mcap`-Dateien darin, einschließlich Unterordnern, werden eingelesen.
Relative Pfade gelten relativ zur `scenes.yml`. Bestehende Dateilisten sind
weiterhin möglich. Auswahl im Szenenrunner:

```bash
python src/scene_pipeline/run_scenes.py --scene countscen1.1
```

Direkte MCAP-Pfade (auch Ordner sind möglich):

```bash
PYTHONPATH=src python -m scene_pipeline \
  --bag /path/part1.mcap /path/part2.mcap \
  --output samples/run_002
```

Es wird normalerweise die **gesamte Aufnahme** untersucht. Das optionale
`--start`/`--end` begrenzt den Zeitraum, in dem Ereignisse ausgelöst werden dürfen:

```bash
PYTHONPATH=src python -m scene_pipeline \
  --scene scene1 \
  --start "2026-06-17T07:47:30+00:00" \
  --end "2026-06-17T07:47:40+00:00" \
  --output samples/section_001
```

Die Grenzen sind `[start, end)`. Vorherige ausgewählte Nachrichten werden
weiterhin gelesen, um TF, Marker, Kalibrierung und Bewegungshistorie aufzubauen.
Eine Teilbereichsanalyse ist daher nicht automatisch ein schneller Dateisprung.

## Sample zu einem festen Zeitpunkt

Der gemeinsame Runner kann statt der automatischen Fahrzeugtrigger **ein Sample
zu einem manuell gewählten Zeitpunkt** erzeugen. Aus dem Ordner `dev`:

```bash
python run.py --run-scenes countscen1.1 \
  --timestamp "2026-06-17 10:07:07.291 AM"
```

Im Repository-Stamm lautet derselbe Aufruf `python dev/run.py ...`.
Die ursprüngliche Schreibweise `--timstamp` ist ebenfalls gültig. Das Datum,
die Uhrzeit und AM/PM dürfen auch ohne Anführungszeichen übergeben werden.
Ohne UTC-Offset gilt **Europe/Berlin**; das Beispiel entspricht
`2026-06-17T08:07:07.291Z`. ISO-Zeitstempel mit explizitem Offset und ganzzahlige
Unix-Nanosekunden werden ebenfalls akzeptiert. Bei mehrdeutigen oder nicht
existierenden Ortszeiten während der Zeitumstellung ist ein Offset erforderlich.

Der Zeitpunkt ist der **Entscheidungs- und Exportzeitpunkt**, nicht der Beginn
einer nachfolgenden Beobachtung. Das Beobachtungsfenster umfasst die vorherigen
`observation_duration_s` Sekunden (im Standardprofil fünf Sekunden). Liegt der
Aufnahmebeginn innerhalb dieses Fensters, wird nur die verfügbare Historie
verwendet. Ältere Nachrichten initialisieren weiterhin TF, Zustände und Historie.
Alle Nachrichten exakt am gewählten Zeitpunkt werden berücksichtigt; spätere
Beobachtungen gelangen nicht in das Sample. Der Zeitpunkt wird nicht auf einen
Tick oder den nächsten Kameraframe gerundet.

Die Episode heißt `manual_timestamp` und besitzt kein auslösendes Fahrzeug.
Die bisherigen Objekt- und Relevanzanalysen sowie der Export von `scene.json`,
`sample_data.json`, `manifest.json`, `camera.jpg`, `scene_all.html` und
`scene_relevant.html` bleiben im gemeinsamen Verarbeitungspfad. Die gültigen
Kamera- und Datenaltergrenzen gelten weiterhin. Fehlt ein erforderliches frisches
Kamerabild, wird das Sample mit `missing_fresh_camera` im Ereignisprotokoll
übersprungen. Zeiten außerhalb der Aufnahme oder der konfigurierten
`timeframe`-Grenzen werden abgelehnt. Für den Zeitparameter genau eine Szene
auswählen; ohne diesen Parameter gelten weiterhin die automatischen Trigger.

Mit `--models baseline` kann direkt anschließend die Modellpipeline laufen.
Auch `python -m scene_pipeline` und `src/scene_pipeline/run_scenes.py` unterstützen
`--timestamp` und `--timstamp`. Aus Python wird der Zeitpunkt in Nanosekunden
über die Konfiguration übergeben:

```python
from dataclasses import replace
from scene_pipeline.io.timestamps import parse_manual_timestamp

config = replace(config, manual_timestamp_ns=parse_manual_timestamp(
    "2026-06-17 10:07:07.291 AM"
))
pipeline = ScenePipeline(config)
```

Konfiguration und Prüfung:

```bash
PYTHONPATH=src python -m scene_pipeline \
  --scene scene2 --config src/scene_pipeline/example.yml \
  --angle 20 --radius 30 --observe 5 --output samples/run_003

PYTHONPATH=src python -m scene_pipeline --scene scene1 --scan-only
PYTHONPATH=src python -m unittest discover -s src/scene_pipeline/tests -v
```

`--scan-only` führt die Auswahl, Analyse und JSON-Prüfung aus, schreibt aber keine
Dateien. `--no-plots` deaktiviert nur die Figure-Erstellung.
`--allow-missing-camera` erlaubt unvollständige, ausdrücklich markierte Samples.
`--queue-count 2` aktiviert zusätzlich die Warteschlangenbedingung.

Die Ausgabe überschreibt keine bestehenden Samples oder Ereignisprotokolle.
Für einen neuen Lauf ein neues Ausgabeverzeichnis verwenden.

## Datenfluss

```mermaid
flowchart TD
    Config[PipelineConfig] --> Rules[Triggergruppen]
    Source[SceneSource + optional TimeFrame] --> Reader[BagReader]
    Registry[ExtractorRegistry] --> Reader
    Reader --> Extract[Extractoren]
    Extract --> Store[StateStore]
    Extract --> History[TrackHistory]
    Extract --> Cache[WindowBuffer]
    Reader --> Camera[CameraBuffer]
    Store --> Context[EvaluationContext]
    History --> Context
    Context --> Rules
    Rules --> Episodes[EpisodeManager]
    Episodes --> Cache
    Cache --> Window[Bestätigtes SceneWindow]
    Window --> Analyze[EgoPathAnalyzer]
    Map[Optionaler MapProvider] --> Analyze
    Analyze --> Result[AnalysisResult]
    Result --> Summary[SummaryBuilder]
    Result --> Plots[ScenePlotter]
    Summary --> Sample[SampleBuilder]
    Plots --> Sample
    Camera --> Sample
    Sample --> Writer[SampleWriter]
```

Der Reader liefert einen Generator. Ein kleiner Zustandsbestand bleibt dauerhaft
verfügbar; umfangreiche Beobachtungsfenster werden nur für aktive Episoden
gesammelt. Plot, JSON und Modellinput bekommen dasselbe Analyseergebnis.

## Module und Schnittstellen

| Ort | Schnittstelle | Aufgabe |
|---|---|---|
| `io/scene_loader.py` | `load_scene(source, config_path)` | Alias oder Pfade auflösen |
| `io/bag_reader.py` | `BagReader.iter_messages(topics, timeframe)` | Geordnet lesen, einmal je Nachricht decodieren |
| `extraction/registry.py` | `register(extractor)`, `extract(message)` | Explizite Topic-Zuordnung |
| `extraction/*.py` | `Extractor.extract(BagMessage)` | Fachliche `ChannelUpdate` erzeugen |
| `state/store.py` | `update(item)`, `snapshot(time)` | Kanäle, Markeraktionen und TF-Zustand |
| `state/history.py` | `motion_duration(id, time, threshold)` | Beobachtete Stillstandsdauer |
| `state/sampling.py` | `build_context(state, history, config)` | Frische Daten und gemeinsame Geometrie |
| `trigger/base.py` | `build_trigger_groups(config)` | Hyperparameter und AND/OR-Verknüpfung |
| `trigger/*.py` | `evaluate(context)` | Auslösebedingungen prüfen |
| `trigger/episodes.py` | `update(time, results)` | Start, Bestätigung, Abbruch, erneute Freigabe |
| `analysis/ego_path.py` | `analyze(window, history)` | Entscheidungsrelevante Elemente |
| `output/summary.py` | `build(window, analysis)` | LLM-Schema und kurze Objekt-IDs |
| `output/plots.py` | `plot(window, analysis, mode, id_map)` | Ganze oder relevante Szene |
| `output/sample.py` | `build(...)` | JSON, Kamera und Plots verbinden |
| `output/writer.py` | `write(sample)` | Nicht überschreibender Export |

`types.py` dokumentiert alle Übergabetypen. `interfaces.py` enthält die kleinen
Protocols für Extractor, Trigger und optionale Karte. Es gibt keine
Vererbungshierarchie für Fachmodule und keine automatische Plugin-Suche.

## Zeit und Bestätigung

Die **MCAP-Aufnahmezeit** dient als Näherung für die damalige Verfügbarkeit.
Sie ist nicht automatisch identisch mit dem Erfassungszeitpunkt eines Sensors.
Beide Zeitstempel werden erhalten. Geometrische Daten benötigen gültige,
hinreichend aktuelle Quellzeiten. Gleichzeitige Nachrichten werden vor der
Prüfung zu einem Empfangszeitpunkt verarbeitet.

1. Ein Trigger meldet `true` mit einer Track-ID.
2. Der `EpisodeManager` öffnet eine Beobachtung.
3. Die nächsten standardmäßig fünf Sekunden werden verfolgt.
4. Bei `false` wird die Beobachtung verworfen.
5. Bei unzureichenden Daten (`unknown`) wird sie als unvollständig beendet.
6. Ist die Bedingung durchgehend erfüllt, wird genau ein Sample erstellt.
7. Erst nach einer zuverlässigen FALSE-Phase kann dieselbe Episode neu auslösen.

Das sind fünf Sekunden **Aufnahmezeit**, keine Wartezeit des Programms.
Nachrichtenlücken verlängern keine Stillstandsdauer. Das Aufnahmeende wird nicht
durch künstliche Zukunftsdaten ergänzt.

Die Standard-Triggerkonfiguration verlangt vor Beginn der fünf Sekunden bereits
eine Sekunde beobachteten Stillstand. Beide Werte sind getrennt einstellbar.
Die Stillstandsdauer ist immer eine beobachtete Mindestdauer innerhalb der
behaltenen Historie, keine Aussage über die Zeit vor der Aufnahme.

Ein neues Objekt mit anderer Track-ID übernimmt keine laufende Beobachtungsdauer.
Mehrere Anker werden als eigene Episoden geführt; überlappende Fenster teilen
die Array-Payloads. Eine Zusammenlegung verschiedener Ereignisse findet nicht
automatisch statt.

## NumPy-Daten statt Punktobjekte

`ObjectBatch` enthält Arrays pro Nachricht, unter anderem:

```python
batch.ids                # (N,) volle Track-IDs
batch.position           # (N, 3), XYZ
batch.orientation        # (N, 4), XYZW
batch.velocity           # (N, 3), lokale Objektachsen
batch.dimensions         # (N, 3)
batch.classifications    # (C, 2), alle Klassifikationen
batch.path_position      # (P, 3), alle Prognosepunkte
batch.path_offsets       # (K+1,), Grenzen je Prognosepfad
```

Arrays sind schreibgeschützt. Beobachtungen werden nicht über Track-Wechsel hinweg
zusammengelegt. Prognosen bleiben an die Nachricht gebunden, in der sie bekannt
waren. Kovarianzen, Beschleunigungen, Klassifikationsalternativen und
Objekt-Footprints des unterstützten PredictedObjects-Schemas bleiben erhalten.

Die Relevanzauswahl verändert die extrahierten Daten nicht. Im RAM werden aber
absichtlich nur aktueller Zustand, begrenzte Bewegungshistorie und aktive
Beobachtungsfenster gehalten. Dies ist kein verlustloses Archiv aller ROS-Topics.

## Neue Extractoren

Ein Extractor deklariert `topics`, `provides` und `extract(message)`.
Beispiel für ein zusätzliches hypothetisches Topic:

```python
from scene_pipeline.extraction.helpers import update
from scene_pipeline.extraction.registry import default_registry

class RoadworksExtractor:
    """Baustelleninformation aus einem projektspezifischen Topic."""
    topics = ("/custom/roadworks",)
    provides = ("roadworks.status",)

    def extract(self, message):
        """Args: BagMessage. Returns: Ein ChannelUpdate."""
        payload = {"active": bool(message.data.active)}
        return (update("roadworks.status", message, payload),)

registry = default_registry()
registry.register(RoadworksExtractor())
```

Die Registry verhindert doppelte Produzenten für denselben Kanal und nicht
deklarierte Ausgabekanäle. Mehrere Consumer können dieselbe decodierte Nachricht
nutzen. Ein neuer Kanal erreicht ohne Pipeline-Änderung den `StateStore`.

Verwendung in Trigger oder Analyse:

```python
item = context.state.get("roadworks.status", max_age_s=0.5)
if item is None:
    # Daten fehlen, sind veraltet oder stammen aus der Zukunft.
    ...
```

Die fachliche Interpretation wird ausdrücklich in der jeweiligen Regel
implementiert. Die bloße Registrierung eines Kanals erfindet keine Relevanzregel.
Für geometrische Daten sind Quellzeit und `frame_id` Pflicht.

## Neue Trigger und Gruppen

Ein Trigger deklariert seinen Namen und seine benötigten Kanäle:

```python
from scene_pipeline.types import TriggerResult

class RoadworksTrigger:
    """Löst bei einer gemeldeten aktiven Baustelle aus."""
    name = "roadworks"
    requires = ("roadworks.status",)

    def evaluate(self, context):
        """Args: EvaluationContext. Returns: Dreiwertiges TriggerResult."""
        item = context.state.get("roadworks.status", max_age_s=0.5)
        if item is None:
            return TriggerResult(self.name, "unknown")
        status = "true" if item.data["active"] else "false"
        return TriggerResult(self.name, status)
```

In `trigger/base.py` werden Instanzen mit ihren Parametern und Gruppen
zusammengesetzt. Alternativ können Gruppen von außen übergeben werden:

```python
from scene_pipeline import ScenePipeline, PipelineConfig
from scene_pipeline.trigger.base import TriggerGroup, build_trigger_groups

config = PipelineConfig()
groups = (
    *build_trigger_groups(config),
    TriggerGroup("roadworks_event", "all", (RoadworksTrigger(),)),
)
pipeline = ScenePipeline(config, registry=registry, trigger_groups=groups)
```

Top-Level-Gruppen sind ODER-Alternativen. Innerhalb einer Gruppe ist `all`
oder `any` möglich. `require_same_anchor=True` bindet UND-Bedingungen an dieselbe
Track-ID. Eine ankerlose Regel ist eine Szenenbedingung und kann mit
objektbezogenen Regeln kombiniert werden.

Der Queue-Trigger zählt eine zusammenhängende Folge langsamer Fahrzeuge
**zwischen dem vorderen Anker und Ego**, mit seitlicher Toleranz und
begrenzten Abständen. Er behauptet ohne Karte keine rechtliche Spurzuordnung.

## Bedeutung der Relevanzanalyse

Der Triggersektor ist unabhängig vom größeren Analysebereich. Die Analyse
berücksichtigt Einflusssektor, nahe Fahrzeuge als Manöverkontext, den
Referenzkorridor und Prognosen, die diesem Korridor nahekommen.

- `blocks_ego_corridor` bedeutet: Die konservative Fahrzeug-Bounding-Box
  überschneidet den Referenzkorridor. Das beweist nicht, dass jede Weiterfahrt
  unmöglich ist oder dass dieses Objekt das Anhalten verursacht hat.
- Der Referenzkorridor folgt der aktuell bekannten geplanten Trajektorie.
  Fehlt sie, wird eine gerade Fortsetzung verwendet und ausdrücklich benannt.
- Eine aufgezeichnete Trajektorie kann bereits ausweichen oder vor dem
  Hindernis enden. Fehlende Überschneidung beweist deshalb keinen freien
  ursprünglichen Fahrweg.
- `predicted_conflict=true` bezeichnet einen möglichen zeitgleichen Konflikt
  konservativer umschließender Kreise. Es ist keine garantierte Kollision.
- Fehlt eine zeitlich definierte Ego-Trajektorie, bleibt der zeitliche Konflikt
  unbekannt. Nur räumliche Prognosen werden trotzdem für Kandidaten verwendet.
- Es wird kein `predicted_conflict=false` als unbelegte Freigabe erzeugt.

Standardabmessungen des Ego-Fahrzeugs und die Korridorbreite sind Annahmen aus
`AnalysisConfig`; für das Fahrzeug anpassen. Der Plot zeichnet Ego am
Pose-Referenzpunkt. Ein genauer versetzter Fahrzeug-Footprint ist eine spätere
Geometrie-Erweiterung.

TF wird über explizite statische und dynamische Ketten zusammengesetzt.
Verwendet wird jeweils eine bereits empfangene Transformation nicht nach der
Messzeit. Es findet keine zukünftige Interpolation statt. Fehlende oder zu alte
Ketten liefern unbekannte Geometrie.

## JSON und Karte

Die Datei `output/scene.schema.json` definiert das Ausgabeformat und wird bei
jedem Export mit `jsonschema` geprüft. JSON enthält echte Zahlen/Booleans/`null`.

`speed_mps` ist ein nichtnegativer Betrag. Vorzeichen stehen separat in
`longitudinal_velocity_mps`. `distance_m` bezeichnet die XY-Entfernung zwischen
Ego-Pose-Referenz und Objektzentrum. `stationary_for_s` ist eine Zahl oder `null`.
Kurze IDs `O1`, `O2`, ... sind innerhalb eines Samples eindeutig; das Manifest
enthält die Original-UUIDs.

Ohne Vektorkarte werden Fahrspuranzahl, Route, Spurlegalität und Fahrspurzuordnung
nicht aus Markern geraten. `UnknownMapProvider` setzt sie auf `null`.
Ein eigener `MapProvider.context(state)` kann die gleichen dokumentierten
Felder mit belegten Werten füllen. Sein Rückgabevertrag ist in
`analysis/map_context.py` sichtbar. Dies ist die Erweiterungsstelle für einen
späteren Lanelet-Loader, noch kein implementierter Lanelet2-Importer.

Beobachtete Ampelgruppen bleiben im JSON. Ein Signalzustand für Ego wird erst
nach expliziter Gruppenzuordnung verwendet. Die Entfernung des Planers steht
unter `planner_reference_distance_m`; sie wird nicht als Haltelinienentfernung
umbenannt. Gezeichnet wird gegebenenfalls ein „Ampel: Planer-Bezugspunkt“.

`rear_gap_safe`, `legal_for_ego` und `clear_to_stop_line` bleiben ohne die
entsprechende fundierte Prüfung `null`. `activity_cues` ist zunächst leer;
es ist noch keine Bildklassifikation oder Aktivitätserkennung enthalten.

## Kamerabild und Export

Das jüngste geeignete Bild muss **empfangen und aufgenommen** worden sein,
bevor die Episode bestätigt wurde. Quellenalter und Empfangsalter sind begrenzt.
Ein späteres Bild wird auch dann nicht verwendet, wenn es näher am gewünschten
Zeitpunkt liegt. Bilder bleiben bis zur Sample-Erstellung komprimiert.

Die Kamera-Kalibrierung wird mitgeführt. Eine 3D-zu-2D-Bounding-Box-Projektion
ist noch keine Funktion dieser Version. Dafür müssen Bildskalierung,
Optik-Koordinatensystem, Kalibrierung und Transformationszeit gemeinsam
ausgewertet werden.

```text
samples/run_001/
├── events.jsonl
└── sample_<hash>/
    ├── scene.json
    ├── camera.jpg
    ├── scene_all.html
    ├── scene_relevant.html
    └── manifest.json
```

Die Plots zeigen den Zustand bei Bestätigung, gemessene Pfade aus dem Fenster
und die dann bekannten Prognosen. Die HTML-Dateien sind interaktiv (Zoom,
Hover, Legende); sie enthalten in dieser Version keine zeitliche Animation.
Plotframes ändern die Analyse nicht.

Beide Plotmodi zeigen den Einflusssektor in transparentem Türkis, den
konfigurierten Nähebereich als orangefarbenen Kreis und den Ego-Korridor als
blaues Band. Kreisradius und Korridorbreite stammen aus `AnalysisConfig`.
Die Korridorfläche folgt denselben erweiterten Pfadsegmenten wie die
Überschneidungsprüfung; ein gerader Ersatzpfad bleibt als Annahme bezeichnet.

Triggerobjekte sind lila. Objekte mit dem Auswahlgrund
`predicted_path_near_corridor` sind dunkeltürkis; diese Farbe bezeichnet
räumliche Prognosenähe und keinen bestätigten zeitgleichen Konflikt.
Lila hat Vorrang, wenn beide Gründe gelten. Umriss, Richtungspfeil,
Prognosepfade und zugehörige Historie verwenden dieselbe Objektfarbe.
Die Darstellung ändert weder Auswahlmasken noch JSON-Inhalte. Bereits
gespeicherte HTML-Dateien müssen durch einen neuen Lauf neu erzeugt werden.

`manifest.json` wird zuletzt geschrieben und kennzeichnet einen abgeschlossenen
Export. Der Sample-Hash berücksichtigt Quellenmetadaten, Bestätigungszeitpunkt,
Episode, Konfiguration und Triggerverdrahtung. Ein externer LLM-Aufruf ist bewusst
separat: `LLMSample.summary` und `image_jpeg` sind die Eingaben für einen später
gewählten Modelladapter. Die Pipeline selbst sendet keine Daten.

## Verwendung aus Python

```python
from scene_pipeline import ScenePipeline, SampleWriter
from scene_pipeline.config import load_config

pipeline = ScenePipeline(load_config("src/scene_pipeline/example.yml"))
writer = SampleWriter("samples/new_run")

for sample in pipeline.iter_samples("scene1", config_path="scenes/scenes.yml"):
    writer.write(sample)

writer.write_events(pipeline.events)
```

Beim vorzeitigen Abbrechen den Generator schließen (`contextlib.closing` oder
`try/finally`), damit offene MCAP-Dateien freigegeben werden. Eine
Pipeline-Instanz verarbeitet Aufnahmen sequenziell; keine gleichzeitigen Läufe
auf derselben Instanz starten.


## LLM-gesteuerte Folgeauswertung

Der neue Modus ist optional; ohne Aktivierung bleibt die bisherige
Einmal-pro-Trigger-Episode-Erzeugung erhalten. Das erste Sample entsteht nach
unveränderter Triggerbestätigung. Anschließend wird dieselbe Situation weiter
beobachtet, selbst wenn der ursprüngliche Trigger wegfällt, etwa weil das
vordere Fahrzeug weiterfährt.

Aus dem Projektverzeichnis:

```bash
python3 dev/run.py --run-scene countscen1.3 \
  --scene-profile profile_followup --followup --no-plots
```

Aus `dev/` entsprechend `python3 run.py ...` verwenden. Optional:

```bash
python3 dev/run.py --run-scene countscen1.3 \
  --scene-profile profile_followup --followup --followup-interval 5 \
  --timestamp "2026-06-17 10:07:05.463 AM"
```

`--timestamp` setzt hier das erste Sample; danach wird die Aufnahme weitergelesen.
`--models baseline` wählt wie bisher die Baseline mit allen Modellen und
Templates; ohne Angabe wird ebenfalls `baseline.yaml` verwendet.
Alternativ überschreibt `--config experiments/configs/baseline.yaml` die
LLM-Konfiguration. `--prepare` ist mit diesem rückgekoppelten Modus nicht
kombinierbar, da dafür tatsächliche Modellantworten erforderlich sind.
Der Modus benötigt die lokalen Modellabhängigkeiten und Gewichte aller in
der LLM-Konfiguration eingetragenen Modelle.

Das neue Profil `params/profile_followup.yml` basiert auf `profile_02.yml` und
enthält einen `followup`-Abschnitt. Er lässt sich ebenso einem eigenen Profil
hinzufügen. `enabled: false` schaltet die Folgeauswertung aus. Die Vorgaben:

- `sample_interval_s: 5.0`: Sample bei t₀, t₀+5 s, t₀+10 s usw.
- `continue_actions: [WAIT, SLOW_DOWN, STOP, ABSTAIN]`: weiter beobachten.
- `stop_actions: [CONTINUE_ROUTE, CONSIDER_LANE_CHANGE_LEFT,
  CONSIDER_LANE_CHANGE_RIGHT, CONSIDER_PASSING_LEFT, CONSIDER_PASSING_RIGHT]`:
  Folgeauswertung beenden.

Die beiden Aktionsmengen müssen das ausgewählte Empfehlungsvokabular vollständig
und überschneidungsfrei aufteilen. Nur eine schema-valide Antwort im Feld
`recommendation` kann eine Sequenz schließen. Fehler und ungültige Antworten
werden gespeichert und führen zum nächsten Termin, nicht zu einer erfundenen
WAIT- oder Abschlussentscheidung.

Modell- und Template-Auswahl sowie ihre Reihenfolge stehen ausschließlich in
`experiments/configs/baseline.yaml` bzw. der ausgewählten LLM-Konfiguration.
Im `followup`-Abschnitt gibt es keine Modellauswahl.

Die Ausführung ist strikt verschachtelt:

```text
Modell 1 laden
  Template 1: Sample → Antwort → Folge-Sample → … → Abschluss
  Template 2: Sample → Antwort → Folge-Sample → … → Abschluss
  … weitere Templates aus der Baseline
Modell 1 entladen
Modell 2 laden
  Template 1: vollständige Folgeauswertung
  Template 2: vollständige Folgeauswertung
  …
Modell 2 entladen
```

Das Modell wird einmal geladen und bleibt über alle Templates hinweg geladen.
Erst nach Abschluss aller Template-Replays wird es entladen. Jedes Template
bekommt einen eigenen kausalen Replay derselben Aufnahme vom gleichen Anfang
bzw. manuellen Startzeitpunkt. Es verwendet eigene Sample-Fenster, Entscheidungen
und Abschlusszeitpunkte. Während Template 1 noch wartet, wird Template 2 nicht
aufgerufen. Erst nach dessen abgeschlossenem Replay beginnt das nächste Template.
Ungültige Antworten führen für das aktuelle Template zu weiteren Auswertungen;
das Aufnahmeende markiert einen noch offenen Fall als unaufgelöst. Danach kann
das nächste Template starten. Beim nächsten Modell werden alle Templates erneut
in derselben Baseline-Reihenfolge ausgeführt. Es werden niemals zwei Modelle
gleichzeitig geladen.

Zeitabstände beziehen sich auf die Aufnahme, nicht auf die Dauer einer Inferenz.
Jedes Folge-Sample verwendet ein neues, kausales Fenster der letzten
`observation_duration_s` Sekunden, aktuelle Daten und ein ausreichend frisches
Kamerabild. Kürzere Intervalle erzeugen überlappende Fenster. Bei fehlendem
Kamerabild wird der Termin protokolliert und übersprungen; das ursprüngliche
Zeitgitter bleibt erhalten. Aufnahme- oder Zeitfensterende beendet offene
Sequenzen ausdrücklich als unaufgelöst. Ein laufender Fall unterdrückt weitere
Trigger-Samples, damit keine parallelen Doppelbewertungen desselben Ego-Falls
entstehen. Nach Abschluss arbeiten die bisherigen Trigger wieder normal.

Ausgabe im neuen Szenenlauf:

- `<model_id>/<variant_id>/sample_*/manifest.json`: zusätzlich `followup` mit
  Sequenz-ID, erstem/vorigem Sample, Index, geplantem Zeitstempel, Modell und Template.
- `<model_id>/<variant_id>/sample_*/llm_runs/*/`: bestehende Prompt-, Rohantwort-,
  Validierungs- und Review-Dateien für dieses Template.
- `<model_id>/<variant_id>/events.jsonl`: Triggerereignisse, Template-Entscheidungen,
  ausgelassene Termine, `followup_closed` / `followup_unresolved`.
- `<model_id>/<variant_id>/monitoring.json`: Statistiken des Template-Replays.
- `<model_id>/monitoring.json`: eine Modell-Ladezeit, aggregierte Anfrage-/Fehlerzahlen
  und die Template-Berichte in Ausführungsreihenfolge.
- `monitoring.json`: gemeinsame Übersicht aller Baseline-Modelle und Templates.

Gespeicherte Samples eines Modells lassen sich gezielt mit
`--sample samples/<typ>/<szene>/<lauf>/<model_id>/<variant_id> --prepare` laden.
Die Baseline bleibt bei diesem Aufruf die Vorgabe für die neu vorzubereitenden Prompts.

Eine Abschlussaktion ist eine LLM-Empfehlung zur weiteren Planerbehandlung,
kein Nachweis eines tatsächlich ausgeführten Manövers. Der Offline-Replay
verändert die aufgezeichnete Ego-Bewegung nicht. Die modellgetrennten Ausgaben
ermöglichen den Vergleich ihrer jeweils unabhängig beendeten Template-Sequenzen.
