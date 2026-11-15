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

Das [Demo-Notebook](../../dev/dev.ipynb) zeigt die methodischen Schritte anhand
kurzer Ausschnitte aus dem vorhandenen Code: Hyperparameter, Ereigniserkennung,
Objektauswahl, Plots, JSON und Übergabe der ausgewählten Fakten an ein
Prompt-Template. Die Verarbeitung läuft direkt über `ScenePipeline`; für die
Darstellung wird das erste bestätigte Sample verwendet. Sample-Dateien werden
nicht exportiert und es findet keine Modellinferenz statt.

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

Die Plots zeigen den Zustand am Entscheidungszeitpunkt, gemessene Pfade aus dem Fenster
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
Pipeline-Instanz verarbeitet Triggerläufe sequenziell; keine gleichzeitigen
`iter_samples()`-Läufe auf derselben Instanz starten.

### Erneute Bewertung zu einem expliziten Zeitpunkt

Nach einer LLM-Antwort wie `WAIT` berechnet der Aufrufer den nächsten
Replay-Zeitpunkt aus `sample.data.scene["decision_time_ns"]`:

```python
t_next_ns = int(sample.data.scene["decision_time_ns"]) + 3_000_000_000
follow_up = pipeline.sample_at(
    "scene1", timestamp_ns=t_next_ns, config_path="scenes/scenes.yml"
)
if follow_up is not None:
    follow_up.plots["relevant"].show()
    # Über den bestehenden LLM-Pfad erneut bewerten; optional writer.write(follow_up).
```

`sample_at(source, *, timestamp_ns, config_path=None)` liefert ein normales
`LLMSample`, ohne einen neuen Trigger zu verlangen oder Dateien zu schreiben.
Der Entscheidungszeitpunkt ist exakt die angegebene ganzzahlige, nicht negative
Unix-Zeit in Nanosekunden. Alle ausgewählten Nachrichten mit Empfangszeit
`<= timestamp_ns` fließen ein, auch alle Nachrichten exakt an der Grenze.
Spätere Messungen werden nicht verwendet; Zustände werden nicht interpoliert.
Quellzeit- und Frischeregeln bleiben erhalten. Fehlt bei `require_camera=True`
ein zulässiges frisches Bild, ist die Rückgabe `None`. Ohne Kamerapflicht wird
ein fehlendes Bild wie bisher im Manifest markiert.

Ungültige Zeitangaben (auch `bool`, Float und String), ein leerer ausgewählter
Nachrichtenstrom sowie Zeiten vor dessen erster oder nach dessen letzter
Nachricht führen zu `ValueError`. Die beiden Endzeitpunkte selbst sind erlaubt.
Quell-, Lese-, Decodierungs- und Extraktionsfehler bleiben explizite Fehler.
Das konfigurierte `timeframe` des Triggerlaufs wird nur für diesen zusätzlichen
Replay neutralisiert; alle fachlichen Einstellungen bleiben erhalten.

Das Manifest kennzeichnet `sampling_mode="timestamp"`, `requested_time_ns` und
`observation_start_ns`. Triggerzeit, Bestätigungszeit und Triggergruppe sind
`None`, Triggeranker leer; ohne Event entsteht kein `trigger_anchor`-Grund.
Wiederholte Aufrufe mit gleicher Quelle, Zeit und wirksamer Konfiguration haben
dieselbe Sample-ID. Objekt-IDs wie `O1` gelten weiter nur innerhalb eines Samples;
für zeitliche Zuordnung dient `manifest["object_id_map"]`.

Ein isoliertes Arbeitsobjekt liest den Aufnahmepräfix erneut, sodass ein
pausierter `iter_samples()`-Iterator derselben Pipeline anschließend fortgesetzt
werden kann. Registry, Extraktoren und MapProvider werden geteilt; eigene
zustandsbehaftete Implementierungen müssen daher für Wiederverwendung geeignet
sein. Der erneute Präfix-Replay kann bei langen Aufnahmen Zeit kosten.
`observation_duration_s` begrenzt hier den Plot-Rückblick; frühere Historie und
persistenter Kontext werden trotzdem aufgebaut. Es gibt keine erneute
Trigger-Bestätigung und keine Wartezeit im Programm. Wiederholungsstrategie,
LLM-Aufruf und maximale Anzahl bleiben beim Aufrufer. Drei Sekunden Replay-Zeit
sind keine Zusage über die reale Rechen- oder Reaktionszeit.


### Full-Rosbag timeline

With plots enabled, the command-line runners also write `scene_timeline.html`
once in the run directory, beside the sample directories and `events.jsonl`.
The two spatial HTML plots remain inside each sample directory. The overview
shows control source, raw trigger activity per vehicle, ego speed in m/s and red
lines at successfully generated sample decision times. `--no-plots` and
`--scan-only` skip the overview.

```python
sample_times = []
for sample in pipeline.iter_samples(source):
    writer.write(sample)
    sample_times.append(int(sample.data.scene["decision_time_ns"]))
writer.write_timeline(pipeline.plot_timeline(source, sample_times))
```

The overview always covers the entire Rosbag, including when sampling uses a
limited timeframe or `--max-samples`. It performs one additional camera-free
replay per call, reusing the registry, context construction and trigger groups;
it does not build samples or alter the sampling instance's state or LLM facts.
Custom stateful extractors/groups must support repeated replay, as for
`sample_at()`. An empty or zero-duration recording raises `ValueError`.
For repeated styling without rereading, use
`RosbagTimelinePlotter` from `scene_pipeline.timeline`: `load(source)` once,
then `plot(sample_times, row_height_px=25, speed_height_px=60)` as needed.
Sample timestamps are absolute integer Unix nanoseconds. The speed strip accepts
1–75 CSS pixels (75 px is approximately 2 cm at nominal 96 dpi).
