# Scene Pipeline: Aufbau, Datenfluss und Erweiterung

Diese Dokumentation beschreibt die aktuelle Implementierung. Sie erklärt,
welche Aufgaben die Module übernehmen, welche Daten sie austauschen und wie
aus einer Aufnahme ein Sample für ein LLM entsteht.

Die kurze Anleitung zum Starten steht in [README.md](README.md).
Der zentrale Ablauf steht in [pipeline.py](pipeline.py).

Die anschließende Modellverarbeitung ist implementiert und ausführlich in der
[Architektur der LLM-Pipeline](../llm_pipeline/ARCHITEKTUR.md) beschrieben.

## 1. Was die Pipeline macht

Die Pipeline durchsucht eine ROS-Aufnahme nach definierten Situationen.
Standardmäßig sucht sie nach einem stillstehenden Fahrzeug vor Ego, dessen
Ausdehnung den Referenzkorridor überschneidet. Eine Situation muss anschließend
über eine konfigurierbare Beobachtungsdauer bestehen bleiben.

Erst nach dieser Bestätigung entstehen:

1. Eine Analyse der relevanten Objekte und des Verkehrskontexts.
2. Eine strukturierte Szenenbeschreibung als JSON.
3. Ein aktuelles Kamerabild.
4. Zwei Plots: gesamte darstellbare Szene und relevante Objekte.
5. Ein Manifest mit Herkunft, Zeitstempeln, Einstellungen und Triggernachweisen.

Die Scene Pipeline führt selbst keinen LLM-Aufruf aus. Ihre Samples werden
von der getrennten LLM-Pipeline geladen, durch Python-Templates beschrieben
und über die vorhandenen Modellwrapper verarbeitet.

### Aufnahme, Episode und Sample sind unterschiedliche Dinge

| Begriff | Bedeutung |
|---|---|
| Szene als Eingabe, etwa `scene1` | Ein Name in `scenes/scenes.yml`, der eine oder mehrere MCAP-Dateien bezeichnet. |
| `TimeFrame` | Optionaler Abschnitt der Aufnahme, in dem Trigger ausgewertet werden dürfen. |
| Episode | Eine zusammenhängende Triggerbeobachtung, gebunden an eine Triggergruppe und gegebenenfalls eine Objekt-ID. |
| `SceneWindow` | Das bestätigte Beobachtungsfenster mit Anfangskontext, zwischenzeitlichen Updates und Endzustand. |
| `LLMSample` | Das daraus erzeugte Paket aus JSON, Kamerabild, Manifest und optionalen Plots. |

Eine Aufnahme kann kein, ein oder mehrere Samples liefern. Es wird nicht
automatisch alle fünf Sekunden ein Sample erzeugt.

## 2. Gesamtübersicht

```mermaid
flowchart TD
    Input["Szenenname oder MCAP-Pfade"] --> Loader["load_scene"]
    Loader --> Source["SceneSource"]
    Config["PipelineConfig und optionaler TimeFrame"] --> Pipeline["ScenePipeline"]
    Source --> Reader["BagReader und RosDecoder"]
    Registry["ExtractorRegistry: registrierte Topics"] --> Reader
    Reader --> Message["BagMessage: decodierte ROS-Nachricht"]
    Message --> Extract["ExtractorRegistry.extract"]
    Extract --> Update["ChannelUpdate"]
    Update --> Store["StateStore: aktueller Zustand"]
    Update --> History["TrackHistory: Geschwindigkeitsverlauf"]
    Update --> Cache["WindowBuffer: aktive Beobachtungen"]
    Message --> Camera["CameraBuffer: komprimierte Bilder"]
    Store --> Context["build_context: EvaluationContext"]
    History --> Context
    Context --> Groups["TriggerGroup: all / any"]
    Groups --> Episodes["EpisodeManager"]
    Episodes -->|started| Cache
    Episodes -->|cancelled oder incomplete| Drop["Fenster verwerfen"]
    Drop --> Cache
    Episodes -->|confirmed| Window["SceneWindow"]
    Cache --> Window
    Store --> Window
    Window --> Analyze["EgoPathAnalyzer"]
    History --> Analyze
    Map["MapProvider: optionale Kartensemantik"] --> Analyze
    Analyze --> Result["AnalysisResult"]
    Result --> Summary["SummaryBuilder"]
    Result --> Plots["ScenePlotter: all / relevant"]
    Summary --> Sample["SampleBuilder: LLMSample"]
    Plots --> Sample
    Camera --> Sample
    Sample --> Writer["SampleWriter"]
    Writer --> Files["JSON + Bild + HTML-Plots + Manifest"]
    Pipeline -.-> Reader
    Pipeline -.-> Groups
    Pipeline -.-> Episodes
    Pipeline -.-> Analyze
    Pipeline -.-> Sample
```

Durchgezogene Pfeile zeigen Daten oder Ereignisse. Die gestrichelten Pfeile
zeigen die Steuerung durch `ScenePipeline`. Der Writer wird vom aufrufenden
Skript verwendet; die Pipeline selbst liefert zunächst Python-Samples.

## 3. Ordnerstruktur und Zuständigkeiten

```text
src/
├── utils/
│   ├── __init__.py
│   └── validation.py
└── scene_pipeline/
    ├── __init__.py
    ├── __main__.py
    ├── demo_scenes.py
    ├── pipeline.py
    ├── config.py
    ├── interfaces.py
    ├── types.py
    ├── example.yml
    ├── requirements.txt
    ├── README.md
    ├── ARCHITEKTUR.md
    ├── io/
    │   ├── scene_loader.py
    │   ├── bag_reader.py
    │   ├── ros_decoder.py
    │   └── camera.py
    ├── extraction/
    │   ├── registry.py
    │   ├── helpers.py
    │   ├── ego.py
    │   ├── objects.py
    │   ├── lanes.py
    │   ├── traffic.py
    │   └── transforms.py
    ├── state/
    │   ├── store.py
    │   ├── history.py
    │   ├── sampling.py
    │   └── window.py
    ├── trigger/
    │   ├── base.py
    │   ├── stopped_vehicle.py
    │   ├── vehicle_queue.py
    │   ├── episodes.py
    │   └── serialization.py
    ├── analysis/
    │   ├── geometry.py
    │   ├── ego_path.py
    │   ├── traffic.py
    │   └── map_context.py
    ├── output/
    │   ├── summary.py
    │   ├── scene.schema.json
    │   ├── plots.py
    │   ├── sample.py
    │   └── writer.py
    └── tests/
        ├── fixtures.py
        ├── test_pipeline.py
        └── test_io_state.py
```

Die Unterpakete besitzen zusätzlich `__init__.py`-Dateien.

| Bereich | Eine zentrale Aufgabe |
|---|---|
| `io` | Datenquelle öffnen, ROS-Nachrichten decodieren und Kamerabilder bereitstellen. |
| `extraction` | ROS-Felder in definierte fachliche Datenkanäle übertragen. |
| `state` | Aktuellen Zustand, begrenzte Historie und Beobachtungsfenster verwalten. |
| `trigger` | Entscheiden, ob und wann eine Situation eine Analyse auslöst. |
| `analysis` | Relevanz und Kontext einer bestätigten Situation bestimmen. |
| `output` | Analyse in JSON, Plots, Bild und Dateien übersetzen. |
| `utils` | Allgemeine Hilfsfunktionen ohne Abhängigkeit von der Szenenpipeline. |

`types.py` enthält die Datenverträge. `interfaces.py` beschreibt die
Erweiterungsschnittstellen. `config.py` enthält die Einstellungen.
`pipeline.py` verbindet die Komponenten.

## 4. Start und Konfiguration

### 4.1 Die Demo

In [demo_scenes.py](demo_scenes.py) wählt die globale Variable die Aufnahme:

```python
SCENE = "scene1"  # Alternativ beispielsweise "scene2".
```

Start aus dem Repository:

```bash
python src/scene_pipeline/demo_scenes.py
```

Die Demo:

1. Erstellt `PipelineConfig` mit fünf Sekunden Beobachtungsdauer.
2. Erstellt `ScenePipeline` und `SampleWriter`.
3. Übergibt `SCENE` und `scenes/scenes.yml` an `iter_samples`.
4. Speichert jedes gelieferte Sample unmittelbar.
5. Schreibt nach Abschluss `events.jsonl`.

Ohne `--output` bekommt jeder Lauf ein eigenes Verzeichnis:

```text
samples/demo_<SCENE>/<UTC-Zeitstempel>/
```

Die Demo lädt `example.yml` nicht automatisch. Sie verwendet die Konfiguration
aus ihrem Python-Code und die dort nicht überschriebenen Standardwerte.

### 4.2 Kommandozeile

[__main__.py](__main__.py) stellt die ausführlichere Kommandozeilenschnittstelle bereit:

```bash
PYTHONPATH=src python -m scene_pipeline \
  --scene scene1 \
  --config src/scene_pipeline/example.yml \
  --output samples/run_001
```

`--no-plots` deaktiviert die Ploterzeugung. `--scan-only` führt die Verarbeitung
einschließlich Sample-Aufbereitung aus, schreibt aber keine Dateien. Es ist
kein reiner Topic- oder Metadaten-Scan.

### 4.3 Die wichtigsten Parameter

Die folgenden Werte sind die Standardwerte in [config.py](config.py).
Eine Einheit im Namen gehört zum Schnittstellenvertrag.

| Parameter | Standard | Bedeutung |
|---|---:|---|
| `observation_duration_s` | 5.0 | Erforderliche Dauer der laufenden Triggerbeobachtung. |
| `max_age_s` | 0.5 | Zulässiges Alter dynamischer Daten; auch Grenze für Lücken in der Bewegungshistorie. |
| `history_s` | 60.0 | Aufbewahrungsdauer der Geschwindigkeitshistorie. |
| `tick_s` | 0.1 | Zeitraster für zusätzliche Prüfungen während des Replays. |
| `rearm_duration_s` | 1.0 | Verlässlich negative Phase vor erneuter Freigabe einer bestätigten Episode. |
| `camera_max_age_s` | 0.5 | Zulässiges Alter des ausgewählten Kamerabildes. |
| `require_camera` | `True` | Ohne geeignetes Bild wird kein Sample ausgegeben. |
| `stopped.opening_angle_deg` | 30.0 | Gesamter Öffnungswinkel des Triggersektors. |
| `stopped.radius_m` | 40.0 | Radius des Triggersektors. |
| `stopped.min_distance_m` | 1.0 | Mindestabstand für Triggerkandidaten. |
| `stopped.max_stationary_speed_mps` | 0.3 | Obergrenze für die Einordnung als stillstehend. |
| `stopped.min_stationary_duration_s` | 1.0 | Erforderlicher beobachteter Stillstand vor Triggerbeginn. |
| `stopped.min_vehicle_count` | 1 | Anzahl qualifizierter Fahrzeuge für ein positives Triggerergebnis. |
| `stopped.require_corridor_overlap` | `True` | Trigger verlangt zusätzlich Korridorüberschneidung. |
| `queue.enabled` | `False` | Zusätzliche Warteschlangenbedingung aktivieren. |
| `analysis.opening_angle_deg` | 100.0 | Öffnungswinkel der größeren Analysezone. |
| `analysis.radius_m` | 60.0 | Radius der Analysezone und Begrenzung des Referenzpfads. |
| `analysis.corridor_half_width_m` | 1.5 | Halbe Breite des Referenzkorridors. |
| `analysis.horizon_s` | 5.0 | Betrachteter Zukunftshorizont vorhandener Prognosen. |
| `analysis.maneuver_context_radius_m` | 30.0 | Umkreis für zusätzliche Fahrzeuge als Manöverkontext. |

Triggersektor und Analysezone sind unabhängig: Ein enger Trigger kann eine
Situation auslösen, deren Analyse auch seitliche oder rückwärtige Fahrzeuge
berücksichtigen soll.

`utils.validation.positive` prüft allgemeine Zahlenbedingungen.
Die Konfigurationsklassen prüfen zusätzlich fachliche Zusammenhänge wie
zulässige Winkel und Mindestanzahlen.

## 5. Welche Daten zwischen den Modulen fließen

Die Pipeline benutzt Klassen für verständliche Datenpakete und Dienste.
Die vielen numerischen Werte liegen innerhalb dieser Pakete in NumPy-Arrays.
Objektorientierung und Array-Verarbeitung ergänzen sich hier.

| Typ aus `types.py` | Inhalt | Typische Übergabe |
|---|---|---|
| `SceneSource` | Szenenname und MCAP-Pfade. | Loader → Reader |
| `BagMessage` | Topic, ROS-Typ, Aufnahmezeit, Reihenfolge und decodierte Nachricht. | Reader → Registry |
| `ChannelUpdate` | Kanalname, Aufnahmezeit, Quellzeit, Koordinatenrahmen und Nutzdaten. | Extractor → Zustandsverwaltung |
| `EgoMotion` | Pose, Geschwindigkeit und Kovarianzen. | Ego-Extractor → `ego.motion` |
| `Trajectory` | Geplante Punkte, Orientierungen, relative Zeiten und Attribute. | Ego-Extractor → `ego.trajectory` |
| `ObjectBatch` | Alle Objekte einer Nachricht einschließlich Prognosen. | Object-Extractor → `objects.tracked` |
| `SceneState` | Zustand der bekannten Kanäle zu einem Auswertungszeitpunkt. | StateStore → Trigger/Analyse |
| `RelativeGeometry` | Ausgerichtete Arrays für Positionen, Abstände und Korridorüberschneidungen. | Geometrievorbereitung → Trigger/Analyse |
| `EvaluationContext` | Zustand, Bewegungshistorie und vorbereitete Geometrie. | `build_context` → Regeln |
| `TriggerResult` | Status, Anker-IDs und Belege. | Regel/Gruppe → EpisodeManager |
| `EpisodeEvent` | Übergang wie `started` oder `confirmed`. | EpisodeManager → Pipeline |
| `SceneWindow` | Bestätigtes Beobachtungsfenster und Endzustand. | WindowBuffer → Analyse |
| `AnalysisResult` | Relevanzmasken, Gründe, Konflikthinweise und Verkehrskontext. | Analyse → JSON/Plot |
| `LLMSample` | Zusammenfassung, Manifest, JPEG und Figuren. | SampleBuilder → Aufrufer/Writer |

### 5.1 ROS-Topic und interner Kanal

Ein ROS-Topic ist der Name in der Aufnahme, beispielsweise:

```text
/localization/kinematic_state
```

Ein Kanal ist der interne Name für seine fachlich aufbereiteten Daten:

```text
ego.motion
```

Trigger müssen deshalb nicht die ROS-Nachrichtenstruktur kennen. Sie arbeiten
mit `context.state.get("ego.motion", max_age_s=...)` oder mit bereits
vorbereiteter Geometrie.

### 5.2 Objektarrays und ihre Indizes

Eine Objekt-Nachricht erzeugt einen `ObjectBatch`. Für `N` Objekte gilt:

```python
batch.ids           # (N,) vollständige Track-IDs
batch.position      # (N, 3) Positionen im ursprünglichen frame_id
batch.orientation   # (N, 4) Quaternionen in Reihenfolge XYZW
batch.velocity      # (N, 3) Geschwindigkeit in Objektachsen
batch.dimensions    # (N, 3) Abmessungen
batch.labels        # (N,) wahrscheinlichste Klasse
```

Zeile `i` bezeichnet in allen diesen Arrays dasselbe Objekt.

Für unterschiedlich lange Prognosen werden flache Arrays mit Offsets verwendet:

```python
path_index = 0
owner_row = batch.path_owner[path_index]
start, end = batch.path_offsets[path_index:path_index + 2]
points = batch.path_position[start:end]
track_id = batch.ids[owner_row]
```

`path_owner` verbindet einen Prognosepfad mit einer Objektzeile.
`path_offsets` bezeichnet den Anfang und das Ende seiner Punkte. Dadurch
braucht nicht jeder Prognosepunkt ein eigenes Python-Objekt.

Klassifikationsalternativen und Footprints verwenden ebenfalls Offset-Arrays.
Die vom Extraktor angelegten Arrays sind schreibgeschützt. Masken wählen
relevante Objekte aus, ohne die ursprüngliche Extraktion zu verändern.
Die umgebenden Dataclasses sind `frozen`; das bedeutet jedoch nicht, dass
jedes darin enthaltene Dictionary automatisch tief unveränderlich ist.

## 6. Einlesen: `io`

### 6.1 `scene_loader.py`

`load_scene(source, config_path)` übersetzt einen Szenennamen oder Dateipfade
in einen `SceneSource`. `validate_source` prüft die Quelle.

`parse_time` übersetzt Zeitangaben in ganzzahlige Unix-Nanosekunden.
ISO-Zeitangaben benötigen eine Zeitzone. Die Umrechnung bewahrt bis zu neun
Nachkommastellen, statt absolute Zeitwerte über Fließkommazahlen zu runden.

### 6.2 `bag_reader.py`

`BagReader.topics()` liest die aufgezeichneten Topic-Typen aus den
MCAP-Zusammenfassungen. Die Implementierung erwartet indexierte MCAP-Dateien
mit Summary. Sie ist kein allgemeiner Reader für jedes ROS-Bag-Format.

`BagReader.iter_messages(topics, timeframe)`:

1. Öffnet die Dateien des `SceneSource`.
2. Wählt die angeforderten Topics aus.
3. Liest und decodiert ihre Nachrichten.
4. Führt mehrere Dateien nach Aufnahmezeit geordnet zusammen.
5. Liefert nacheinander `BagMessage`-Instanzen.

Bei gleicher Aufnahmezeit sorgen Dateiindex und Nachrichtenreihenfolge für
eine stabile Reihenfolge. Es wird keine vollständige Aufnahme als große
Liste oder als DataFrame geladen.

### 6.3 `ros_decoder.py`

`RosDecoder` übernimmt die technische Decodierung der gespeicherten ROS-Daten.
Für das unterstützte ältere `TrafficLightArray`-Schema gibt es zusätzlich
eine gezielte IDL-Konvertierung. Unbekannte Varianten werden nicht geraten.

Decoder und Extractor haben unterschiedliche Aufgaben:

```text
Gespeicherte Bytes → RosDecoder → ROS-Nachricht
ROS-Nachricht     → Extractor  → ChannelUpdate mit fachlichen Daten
```

Der Decoder entscheidet weder über Relevanz noch über Trigger.

### 6.4 `camera.py`

`CameraBuffer` hält einen kurzen Verlauf komprimierter Bilder.
Die ROS-Nachricht wird beim Lesen decodiert; die Bildpixel werden erst bei
der Sample-Erstellung mit Pillow decodiert und als RGB-JPEG ausgegeben.

`CameraInfoExtractor` stellt Kalibrierungsdaten als persistenten Kanal
`camera.calibration` bereit.

## 7. Fachliche Extraktion: `extraction`

### 7.1 Registry

`ExtractorRegistry` ist eine explizite Zuordnung von Topics zu Extraktoren.
Ein Extraktor bietet folgende Schnittstelle:

```python
topics: tuple[str, ...]
provides: tuple[str, ...]

def extract(message: BagMessage) -> tuple[ChannelUpdate, ...]:
    ...
```

Die Registry:

- sammelt die benötigten ROS-Topics;
- leitet Nachrichten nur an zugeordnete Extraktoren weiter;
- verhindert zwei Produzenten für denselben Kanal;
- prüft, ob ausgegebene Kanäle vorher deklariert wurden;
- prüft, ob für die benötigten Triggerkanäle Produzenten existieren.

Ein registrierter Produzent garantiert noch nicht, dass sein Topic tatsächlich
im Bag vorkommt. Fehlende Topics werden in den Laufmetadaten dokumentiert.
Die jeweiligen Regeln müssen mit fehlenden Daten umgehen.

### 7.2 Standardextraktoren

| Klasse | Eingabe | Ausgabekanäle |
|---|---|---|
| `EgoExtractor` | Kinematik, Gangstatus, geplante Trajektorie. | `ego.motion`, `ego.gear`, `ego.trajectory` |
| `ObjectExtractor` | `/perception/object_recognition/objects` | `objects.tracked` |
| `LaneExtractor` | Drivable-Lane-Marker und Intersection-Debug-Marker. | `lanes.markers`, `traffic.intersection_markers` |
| `TrafficExtractor` | Gruppierte Signale, zwei Kamera-Klassifikationsquellen und Velocity Factors. | `traffic.signals`, `traffic.front`, `traffic.long`, `traffic.planning_factors` |
| `TransformExtractor` | `/tf` und `/tf_static` | `transforms.dynamic`, `transforms.static` |
| `CameraInfoExtractor` | Konfiguriertes CameraInfo-Topic. | `camera.calibration` |

`default_registry()` enthält die ersten fünf Extraktoren.
`ScenePipeline` ergänzt bei Verwendung dieser Standardregistry den
`CameraInfoExtractor`.

Die konkreten Topic-Konstanten stehen in den jeweiligen Extraktor-Dateien.
`helpers.py` enthält kleine Konvertierungen für Arrays, XYZ, Quaternionen,
Zeitstempel und das Erstellen von `ChannelUpdate`.

Die Extraktoren bewerten noch nicht, ob ein Objekt die nächste Fahrentscheidung
beeinflusst. So können mehrere Regeln dieselben extrahierten Daten verwenden.

## 8. Zustand und Speicher: `state`

### 8.1 `StateStore`: Was ist aktuell bekannt?

`StateStore.update(item)` aktualisiert einen Kanal.
`snapshot(timestamp_ns)` erzeugt einen `SceneState` für die Auswertung.

Für gewöhnliche Kanäle bleibt der aktuelle Stand erhalten. Eine leere
Objektliste ersetzt beispielsweise eine vorherige nichtleere Liste.
Ältere Quellzeitstempel überschreiben bei gewöhnlichen Kanälen nicht einfach
einen neueren Stand.

Es gibt zwei spezielle Zustandsregeln:

- **TF:** Statische Kanten werden zusammengeführt; dynamische Kanten behalten
  eine begrenzte Historie für die zeitabhängige Transformationssuche.
- **Marker:** `ADD`, `DELETE`, `DELETEALL` und Lebensdauern werden verarbeitet.
  Eine leere Marker-Nachricht löscht nicht automatisch sämtliche alten Marker.

`SceneState.get(name, max_age_s)` prüft die Verfügbarkeit eines Kanals.
Für dynamische Daten berücksichtigt es sowohl Aufnahme- als auch Quellzeit.
Persistente Daten wie Kalibrierung werden anders behandelt als dynamische Messungen.

### 8.2 `TrackHistory`: Wie lange wurde Stillstand beobachtet?

Die Historie speichert Zeitstempel und Geschwindigkeiten für Ego und Track-IDs.
Sie speichert keine zweite Kopie aller Objektgeometrien.

```python
duration = history.motion_duration(
    identity,
    timestamp_ns,
    max_speed_mps,
)
```

Die Rückgabe ist:

- eine beobachtete Dauer in Sekunden bei Stillstand;
- `0.0`, wenn die aktuelle Geschwindigkeit über der Schwelle liegt;
- `None`, wenn die Aussage wegen fehlender oder veralteter Daten unbekannt ist.

Doppelte Quellzeitstempel verlängern die Dauer nicht. Große Messlücken
unterbrechen den nachweisbaren Stillstand. Verschwindet eine ID aus einer
Objekt-Nachricht, wird ihre Bewegungshistorie entfernt.

Die Dauer ist eine **beobachtete Mindestdauer innerhalb der behaltenen Historie**.
Sie sagt nicht, wie lange ein Fahrzeug schon vor Beginn der Aufnahme stand.

### 8.3 `sampling.py`: Gemeinsame Geometrie vorbereiten

`build_context(state, history, config)` erstellt den `EvaluationContext`.

Es prüft die benötigten Daten und berechnet:

1. Eine Transformation aus dem Objekt-Koordinatensystem in das Ego-System.
2. Objektpositionen und Orientierungen relativ zu Ego.
3. Geschwindigkeitsbeträge und XY-Abstände.
4. Gültigkeitsmasken und konservative Objektabmessungen.
5. Den Referenzpfad und die Korridorüberschneidungen.

Der Ego-Bezug verwendet seine aktuell verfügbare Pose. Die Objekte werden
geometrisch transformiert; ihre Bewegung zwischen Mess- und Auswertungszeit
wird dabei nicht automatisch extrapoliert.

Eine TF-Kette verwendet bereits empfangene Transformationen mit passenden
Quellzeiten. Fehlende oder zu alte Transformationen führen zu unbekannter
Geometrie, nicht zu einer erfundenen Identitätstransformation.

Der Referenzpfad folgt möglichst der aktuell bekannten Ego-Trajektorie.
Ist sie nicht nutzbar, wird eine gerade Fortsetzung verwendet:
`straight_heading_fallback`. Diese Herkunft bleibt im Ergebnis sichtbar.

### 8.4 `WindowBuffer`: Was wird während der fünf Sekunden gesammelt?

Beim Ereignis `started` speichert der Buffer den Anfangskontext.
Danach werden neue `ChannelUpdate`-Referenzen an das aktive Fenster angehängt.

Bei `confirmed` entsteht ein `SceneWindow`. Bei `cancelled` oder `incomplete`
wird das Fenster verworfen.

Mehrere aktive Fenster können dieselben Array-Daten referenzieren.
Die Listen der Referenzen wachsen trotzdem mit Anzahl und Dauer der aktiven
Fenster. Es gibt keinen unbegrenzt gespeicherten Verlauf aller Aufnahmen.

Das Fenster enthält auch den bereits bekannten Anfangskontext. Einzelne
Updates können deshalb älter sein als `window.start_ns`.

## 9. Trigger und Bestätigung

### 9.1 Einzelne Regeln

Jeder Trigger besitzt:

```python
name: str
requires: tuple[str, ...]

def evaluate(context: EvaluationContext) -> TriggerResult:
    ...
```

Der Rückgabestatus ist dreiwertig:

| Status | Aussage |
|---|---|
| `"true"` | Die Regel hat passende Belege gefunden. |
| `"false"` | Die Regel ist mit den verfügbaren Daten nicht erfüllt. |
| `"unknown"` | Die Daten reichen für die Auswertung nicht aus. |

`anchors` enthält die vollständigen Track-IDs, an die die Regel gebunden ist.
Eine Regel ohne Objektbezug kann ohne Anker arbeiten.
`evidence` dokumentiert Messwerte und Gründe.

### 9.2 `StoppedVehicleAheadTrigger`

Die Regel verlangt standardmäßig:

1. Nutzbare Ego- und Objektgeometrie.
2. Fahrzeugklasse: Auto, Lkw, Bus oder Anhänger.
3. Objektzentrum innerhalb des konfigurierten Sektors und Distanzbereichs.
4. Geschwindigkeit unter der Stillstandsschwelle.
5. Ausreichend lange beobachteten Stillstand.
6. Überschneidung der Objektausdehnung mit dem Referenzkorridor.
7. Mindestens die konfigurierte Anzahl qualifizierter Fahrzeuge.

Der Sektor prüft das Objektzentrum. Die Korridorprüfung berücksichtigt
dagegen die Ausdehnung des Objekts.

Diese Regel verlangt derzeit nicht zusätzlich, dass Ego selbst stillsteht.
Falls dies eine Auslösebedingung werden soll, kann eine weitere Ego-Regel
mit `all` verbunden werden.

### 9.3 `VehicleQueueTrigger`

Die optionale Regel sucht hinter einem vorderen Anker weitere langsame
Fahrzeuge **zwischen diesem Anker und Ego**.

Sie verwendet Mindestanzahl, seitliche Toleranz, maximale Längsabstände und
eine Geschwindigkeitsschwelle. Standardmäßig sind zwei folgende Fahrzeuge,
15 m maximaler Längsabstand, 1,5 m seitliche Toleranz und 0,5 m/s eingestellt.

Sie prüft eine geometrische Fahrzeugfolge. Ohne Karte ist das keine
nachgewiesene gemeinsame Fahrspur.

### 9.4 `trigger/base.py`: Regeln verbinden

Hier werden Trigger mit ihren Hyperparametern initialisiert und gruppiert:

```text
Standard:
    stopped_vehicle
        all(StoppedVehicleAheadTrigger)

Mit queue.enabled:
    stopped_vehicle_with_queue
        all(StoppedVehicleAheadTrigger, VehicleQueueTrigger)
```

Eine Gruppe unterstützt `all` und `any`.

- Bei `all` dominiert `false`; ansonsten verhindert `unknown` die Bestätigung.
- Bei `any` reicht ein positives Ergebnis. Ohne positives Ergebnis bleibt
  ein enthaltenes `unknown` unbekannt.
- Bei `all` und `require_same_anchor=True` müssen objektbezogene positive
  Regeln mindestens eine gemeinsame Track-ID liefern.

So reicht nicht „Fahrzeug A steht still“ zusammen mit „Fahrzeug B hat eine
Warteschlange“, um eine gemeinsame Objektbedingung zu erfüllen.

Mehrere Gruppen auf oberster Ebene sind unabhängige Auslösealternativen.
Sie können eigene, auch überlappende Samples erzeugen.

`serialization.py` beschreibt diese Verdrahtung samt Parametern für das
Manifest. Es führt selbst keine Triggerprüfung aus.

### 9.5 `EpisodeManager`: Aus einem Treffer wird eine bestätigte Situation

```mermaid
stateDiagram-v2
    [*] --> Bereit
    Bereit --> Beobachten: true / started
    Beobachten --> Beobachten: true, gleicher Anker
    Beobachten --> Bereit: false / cancelled
    Beobachten --> Bereit: unknown oder Aufnahmeende / incomplete
    Beobachten --> Bestaetigt: Dauer erreicht und true / confirmed
    Bestaetigt --> Bestaetigt: true oder unknown
    Bestaetigt --> Freigabephase: Anker verlässlich nicht mehr erfüllt
    Freigabephase --> Bestaetigt: true oder unknown
    Freigabephase --> Bereit: negative Dauer erreicht / rearmed
```

Pro Kombination aus Gruppenname und Anker gibt es eine Episode.
Der Schlüssel sieht beispielsweise so aus:

```text
stopped_vehicle:<vollständige Track-ID>
```

Eine andere Track-ID übernimmt keine bereits gesammelte Beobachtungsdauer.
Ankerlose Regeln verwenden intern `__scene__`.

Nach `confirmed` wird für diese Episode kein weiteres Sample erzeugt,
solange sie nicht erneut freigegeben wurde. Eine Datenlücke mit `unknown`
gilt nicht als Beweis, dass die Situation vorbei ist.

### 9.6 Beispiel mit Zeitachse

Angenommen, ein Fahrzeug ist ab Aufnahmezeit `t = 10 s` nachweisbar stillstehend:

| Zeitpunkt | Vorgang |
|---|---|
| `t = 10 s` | Beginn der beobachteten Stillstandshistorie. |
| `t = 11 s` | Eine Sekunde Stillstand erreicht; Trigger wird positiv, Fenster startet. |
| `t = 11…16 s` | Neue Daten kommen in das Fenster; Trigger und Datenfrische werden weiter geprüft. |
| `t = 16 s` | Nach fünf Sekunden positiver Beobachtung wird die Episode bestätigt. |
| Danach | Analyse, Kameraauswahl, JSON und Plots beziehen sich auf die Bestätigung bei `t = 16 s`. |

Die tatsächlichen Übergangszeiten hängen auch von den Nachrichten- und
Auswertungszeitpunkten ab. Fährt das Fahrzeug vorher los, wird das Fenster
abgebrochen. Endet die Aufnahme vor der Bestätigung, wird keine Zukunft ergänzt.

## 10. Zeitliche Korrektheit

Die Pipeline unterscheidet:

- **`received_ns`:** MCAP-Aufnahmezeit als Näherung dafür, wann die Information
  verfügbar war.
- **`source_ns`:** Quellzeit einer Messung, häufig aus dem ROS-Header.
- **Auswertungszeit:** Zeitpunkt, bis zu dem die Pipeline Daten verwenden darf.

Die Aufnahmezeit ist nicht automatisch der tatsächliche Empfangszeitpunkt
in allen Fahrzeugsystemen. Die Genauigkeit der zeitlichen Zuordnung hängt
auch von der Synchronisation der aufgezeichneten Uhren ab.

`ScenePipeline` verarbeitet alle Nachrichten mit gleicher Aufnahmezeit,
bevor sie die Regeln für diesen Zeitpunkt auswertet. Dadurch kann eine genau
zur Bestätigungszeit eintreffende Meldung den Zustand noch verändern.

Zwischen Nachrichten werden Timerprüfungen durchgeführt. Die Bestätigung
ist nicht einfach auf das nächste `tick_s`-Raster gerundet. Nach der letzten
Nachricht wird die Aufnahme nicht künstlich bis zum nächsten Termin verlängert.

Die fünf Sekunden sind **Aufnahmezeit**. Der Programmablauf muss nicht fünf
Sekunden Echtzeit warten.

### Optionaler TimeFrame

`TimeFrame(start_ns, end_ns)` verwendet das Intervall `[start, end)`.
Ohne Grenzen wird die gesamte Aufnahme verarbeitet.

Ausgewählte Nachrichten vor `start` werden weiterhin gelesen, um Zustand,
Kalibrierung, TF und Historie aufzubauen. Sie lösen noch keine Episoden aus.
Ein Zeitfenster bedeutet deshalb derzeit keinen direkten Sprung zur
Startposition in der Datei.

## 11. Analyse mit `EgoPathAnalyzer`

Ein Trigger beantwortet: **Soll diese Situation ausführlich verarbeitet werden?**

Die Analyse beantwortet: **Welche Informationen gehören zum Entscheidungskontext?**

`analyze(window, history)` arbeitet mit dem Endzustand des bestätigten Fensters.
Es erzeugt ein gemeinsames `AnalysisResult` für JSON und Plots.

Ein geometrisch auswertbares Objekt wird relevant, wenn mindestens eines gilt:

- Es befindet sich im Einflusssektor.
- Es ist ein nahes Fahrzeug im konfigurierten Manöverumkreis.
- Seine Ausdehnung überschneidet den Referenzkorridor.
- Eine aktuell verfügbare Prognose verläuft nahe am Korridor.
- Es ist Anker des bestätigten Triggers.

Die Relevanzgründe werden pro Objekt gespeichert, beispielsweise
`inside_influence_sector`, `occupies_reference_corridor` oder `trigger_anchor`.

### Geplante Trajektorie und Objektprognosen

Es werden nur Prognosen aus bereits verfügbaren Nachrichten verwendet.
Eine Prognose darf Punkte nach dem Entscheidungszeitpunkt enthalten: Diese
Punkte sind eine damals bekannte Vorhersage, keine später beobachtete Wahrheit.

Die Analyse begrenzt die betrachteten Objektprognosen auf `horizon_s`.
Für zeitliche Konflikte muss zusätzlich die Ego-Trajektorie eine nutzbare,
streng steigende Zeitachse besitzen. Wiederholte Nullzeiten reichen nicht.

`predicted_conflict=True` bedeutet einen möglichen zeitgleichen Überlapp
konservativer umschließender Kreise. Daraus folgt keine garantierte Kollision.
Wenn kein solcher Konflikt belegt wird, exportiert diese Implementierung
`None` statt einer pauschalen Freigabe mit `False`.

### Unbekannte Geometrie

Fehlt die Koordinatenbeziehung, können frische Objektbeobachtungen trotzdem
als unsicher erhalten bleiben. Ihre Entfernungen werden dann beispielsweise
`null`, und die Relevanz erhält den Status `unknown`.

Der JSON-Export und der Relevanzplot enthalten ausschließlich `relevant`.
Unsichere Objekte bleiben im Analysekontext erhalten; ihre Anzahl wird als
`selection_quality.excluded_uncertain_count` im Manifest und in SampleData
dokumentiert. Eine leere ausgewählte Objektliste beweist daher keine freie Straße.

### Bedeutung von „blockiert“

`blocks_ego_corridor` bedeutet eine geometrische Überschneidung mit dem
Referenzkorridor. Es beweist weder eine rechtliche Sperre noch die Ursache
des aktuellen Ego-Stillstands.

Ein geplanter Pfad kann schon ausweichen oder vor dem Hindernis enden.
Das Fehlen einer Überschneidung beweist deshalb keinen freien ursprünglichen Weg.
Der Export benennt die Definition und verwendet
`causal_relationship: "not_established"`.

## 12. Ampeln, Kreuzungen und Karten

`TrafficExtractor` erhält Ampelbeobachtungen und Planerhinweise getrennt.
`analysis/traffic.py` verbindet die aktuell nutzbaren Informationen.

Für einen Ego-bezogenen Ampelzustand braucht es eine explizite Zuordnung
zu einer Signalgruppe. Die aktuelle Interpretation erkennt eindeutig
leuchtende kreisförmige Signale als `red`, `amber` oder `green`.
Komplexe oder uneindeutige Kombinationen bleiben unbekannt.

Die Standardanalyse verwendet die gruppierten Signale aus `traffic.signals`.
Die zusätzlich extrahierten Kameraquellen `traffic.front` und `traffic.long`
werden nicht automatisch zu einer neuen Ampelfusion zusammengeführt.

Die Entfernung aus einem Planerhinweis steht unter
`planner_reference_distance_m`. Sie wird nicht automatisch als vermessene
Haltelinienentfernung ausgegeben.

Intersection-Marker belegen zunächst vorhandene Planergeometrie. Sie liefern
allein noch keine verlässliche Kreuzungsentfernung oder Spurlegalität.

### `MapProvider`

Die Schnittstelle lautet:

```python
def context(state: SceneState) -> dict:
    ...
```

Der Standard `UnknownMapProvider` liefert unbekannte Werte für Route,
Fahrspuren, rechtliche Befahrbarkeit, Haltelinie und Kreuzungsbeziehungen.

Ein eigener Provider kann unter anderem ergänzen:

- `route` und `left_lane`;
- `intersection`;
- `object_lanes`, indiziert nach vollständiger Track-ID;
- `signal_group_id`;
- `distance_to_stop_line_m`;
- `available`.

Der vollständige Rückgabevertrag ist in
[analysis/map_context.py](analysis/map_context.py) sichtbar.
Ein Lanelet2-Importer ist noch nicht implementiert.
Ein neuer Provider muss weiterhin die erforderlichen Strukturen liefern;
ein beliebiges unvollständiges Dictionary genügt nicht.

## 13. JSON, Kamerabild, Plots und Export

### 13.1 `SummaryBuilder`

`build(window, analysis)` liefert:

```text
(Szenen-Dictionary, Zuordnung kurzer IDs zu vollständigen Track-IDs)
```

Die wichtigsten JSON-Bereiche sind:

| Bereich | Inhalt |
|---|---|
| `route` | Fahrtrichtung und Fahrspurinformationen, soweit belegt. |
| `left_lane` | Eigenschaften der linken Spur, soweit belegt. |
| `ego` | Geschwindigkeitsbetrag und Gang. |
| `objects` | Ausschließlich relevante Objekte mit Abständen, Bewegung und Gründen. |
| `traffic_signal` | Zugeordneter Signalzustand, Beobachtungen und Planerreferenz. |
| `intersection` | Kartenkontext und Verfügbarkeit von Planergeometrie. |
| `ego_waiting` | Beobachtete Wartezeit und geometrische Blockadekandidaten. |
| `analysis` | Verwendete Definitionen, Korridorherkunft und Analysehorizont. |

Objekte bekommen samplelokale IDs `O1`, `O2`, … .
Diese IDs sind nicht als dauerhafte Identitäten über mehrere Samples gedacht.
Die Zuordnung zu den Original-Track-IDs steht im Manifest.

Wichtige Werte:

- `speed_mps` ist ein nichtnegativer Geschwindigkeitsbetrag.
- `longitudinal_velocity_mps` enthält die Bewegungskomponente entlang der
  Ego-Ausrichtung; sie ist keine um die Ego-Geschwindigkeit bereinigte Relativgeschwindigkeit.
- `distance_m` ist der XY-Abstand vom Ego-Pose-Bezugspunkt zum Objektzentrum.
- `stationary_for_s` ist eine Zahl oder echtes JSON-`null`.
- `blocking_object_id` bezeichnet den nächsten passenden Blockadekandidaten;
  `blocking_object_ids` enthält alle ermittelten Kandidaten.

Das Schema [output/scene.schema.json](output/scene.schema.json) und zusätzliche
Konsistenzprüfungen kontrollieren Datentypen und Referenzen. Es werden weder
`"null"` als Text noch `NaN` als JSON-Zahl exportiert.

### 13.2 Kameraauswahl

`CameraBuffer.select(window.end_ns)` wählt das geeignete Bild mit der neuesten
Quellzeit. Aufnahme- und Quellzeit müssen beide:

1. spätestens am Entscheidungszeitpunkt liegen;
2. innerhalb von `camera_max_age_s` liegen.

Ein später aufgenommenes Bild wird nicht verwendet, nur weil es zeitlich
näher liegt.

Fehlt ein geeignetes Bild und ist `require_camera=True`, wird die bestätigte
Episode als `sample_skipped` mit Grund `missing_fresh_camera` protokolliert.
Die Episode bleibt bestätigt; es gibt keinen automatischen nachträglichen
Bildabruf oder erneuten Sampleversuch für dieselbe Episode.

### 13.3 `ScenePlotter`

Die beiden Plotmodi verwenden dasselbe Analyseergebnis:

- `all`: alle mit der vorhandenen Geometrie darstellbaren aktuellen Objekte;
- `relevant`: die durch die Auswahlmasken berücksichtigten darstellbaren Objekte.

Gezeichnet werden unter anderem Ego, Objekte, gemessene Pfade aus dem
Beobachtungsfenster, aktuell bekannte Prognosen, Referenzpfad und Einflusszone.
Lane-/Intersection-Marker und ein Ampel-Planerbezugspunkt können hinzukommen.

Die Darstellung verwendet Ego-Koordinaten am Bestätigungszeitpunkt.
Ein Plot ist kein Verlauf aller jemals im Bag vorhandenen Objekt-IDs.
Die HTML-Dateien bieten Zoom, Hover und Legende, derzeit aber keinen
Zeitschieberegler und keine Animation.

### 13.4 `SampleBuilder` und `SampleWriter`

`SampleBuilder.build(...)` verbindet Analyse, Zusammenfassung, Kamera und
Plots zu einem `LLMSample`. Es liefert `None`, wenn ein erforderliches Bild fehlt.

Zusätzlich erstellt es `SampleData`: eine vom laufenden Zustand unabhängige
Kopie der relevanten Szenenfakten, Kamerametadaten und Auswahlqualität.
Dieses Paket ist die gemeinsame Eingabe aller späteren Python-Templates.
`summary` bleibt als Szenenbeschreibung für bestehende Aufrufer verfügbar.

Das Manifest dokumentiert unter anderem:

- Quelle und Dateimetadaten;
- Triggerbeginn und Bestätigungszeitpunkt;
- Triggergruppe, Anker und Belege;
- Konfiguration und Regelverdrahtung;
- Original-Track-IDs;
- Kamerazeiten und Datenalter;
- fehlende Topics.

Der Sample-Hash berücksichtigt Dateipfade, Größe und Änderungszeit sowie
Zeitpunkt, Episode, Konfiguration und Triggerverdrahtung. Es ist kein
vollständiger Inhalts-Hash der Aufnahme oder des gesamten Programmcodes.

`SampleWriter.write(sample)` schreibt das Sample:

```text
samples/run_001/
├── events.jsonl
├── scene_timeline.html
└── sample_<hash>/
    ├── scene.json
    ├── sample_data.json
    ├── camera.jpg
    ├── scene_all.html
    ├── scene_relevant.html
    └── manifest.json
```

Bild und Plots fehlen, wenn die jeweilige Ausgabe deaktiviert oder das Bild
ausdrücklich optional ist. Das Manifest wird zuletzt geschrieben. Sein
Vorhandensein kennzeichnet den abgeschlossenen Export; das gesamte
Verzeichnis wird nicht als eine atomare Dateioperation geschrieben.

Vorhandene Sampleverzeichnisse und Ereignisprotokolle werden nicht überschrieben.

`ScenePipeline.plot_timeline(source, sample_timestamps_ns)` erstellt zusätzlich
eine Übersicht über das gesamte Rosbag: Steuerungsquelle, rohe Trigger-Aktivität
je Gruppe/Track und Ego-Geschwindigkeit. Die Marker stammen ausschließlich aus
den erfolgreich erzeugten Samples. Ein separater vollständiger Replay in
`timeline.py` verwendet dieselbe Registry, Zustandsaufbereitung und Triggergruppen,
aber keine Kamera, Episodenbestätigung oder Sample-Analyse. Zeitgrenzen der
Sample-Auswahl werden dabei ignoriert; Sample-Zustand und LLM-Fakten bleiben
unverändert. Das kostet einen zusätzlichen Lesedurchlauf pro Aufruf.
`output/timeline.py` zeichnet nur die gesammelten Daten. Die Entrypoints schreiben
mit `SampleWriter.write_timeline` einmal `scene_timeline.html` im Laufordner.
Auch diese Datei wird nicht überschrieben; deaktivierte Plots überspringen sie.


## 14. Wie `ScenePipeline` die Schritte verbindet

Die Methoden in [pipeline.py](pipeline.py) haben folgende Aufgaben:

| Methode | Aufgabe |
|---|---|
| `__init__` | Dienste, Registry, Triggergruppen und Analyse zusammenstellen; Kanalproduzenten prüfen. |
| `_reset` | Zustände, Historien, Fenster, Kamera und Episoden für einen neuen Lauf zurücksetzen. |
| `iter_samples` | Szene auflösen, verfügbare Topics prüfen und den Reader starten. |
| `plot_timeline` | Vollständige Rosbag-Übersicht unabhängig vom Sample-Replay erzeugen. |
| `iter_from_messages` | Chronologischen Nachrichtenstrom verarbeiten und Samples liefern. |
| `_consume` | Eine Nachricht an Kamera und Registry geben; Updates an die Zustandsdienste verteilen. |
| `_advance_timers` | Fällige Auswertungen vor der nächsten Nachricht durchführen. |
| `_inside_window` | Prüfen, ob die untere TimeFrame-Grenze erreicht wurde. |
| `_evaluate` | Kontext aufbauen, Regeln prüfen und Episodenübergänge bearbeiten. |
| `_record_event` | Einen Übergang im Ereignisprotokoll festhalten. |

`message_time` ist lediglich der Gruppierungsschlüssel für gleiche Aufnahmezeiten.

Vereinfacht entspricht der Ablauf:

```text
Nachricht lesen
    → fällige frühere Timer auswerten
    → alle Nachrichten desselben Aufnahmezeitpunkts anwenden
    → bei Bedarf Trigger auswerten
    → Episodenübergänge bearbeiten
    → nur bei Bestätigung analysieren und Sample liefern
```

Die Registry, Historie und ein Grundzustand laufen schon vor dem ersten
Trigger. „Aufwecken“ bedeutet hier das Öffnen des Beobachtungsfensters und
später das Starten der aufwendigeren Analyse und Ausgabe.

Der Reader lädt die nächsten fünf Sekunden nicht auf einmal nach. Er liest
weiter vorwärts, während das Fenster neue Updates sammelt.

## 15. Die Pipeline aus Python verwenden

Das folgende Beispiel wird mit `src` im Python-Suchpfad ausgeführt,
beispielsweise über `PYTHONPATH=src python mein_skript.py`.

```python
from contextlib import closing

from scene_pipeline import PipelineConfig, SampleWriter, ScenePipeline

config = PipelineConfig(observation_duration_s=5.0)
pipeline = ScenePipeline(config, plots=True)
writer = SampleWriter("samples/my_new_run")

with closing(
    pipeline.iter_samples("scene1", config_path="scenes/scenes.yml")
) as samples:
    for sample in samples:
        writer.write(sample)

writer.write_events(pipeline.events)
```

Der Generator erlaubt die unmittelbare Verarbeitung jedes Samples.
Mit `closing` werden offene Dateien auch bei vorzeitigem Schleifenabbruch
geschlossen.

`iter_from_messages(source, messages)` ist die Schnittstelle für bereits
decodierte Nachrichten, beispielsweise für Tests oder einen späteren anderen
Reader. Die Nachrichten müssen chronologisch nach `received_ns` sortiert sein.

Eine Pipelineinstanz ist für sequenzielle Läufe gedacht, nicht für mehrere
gleichzeitige Aufnahmen.

## 16. Erweiterungen ohne Umbau des gesamten Ablaufs

### 16.1 Einen Extraktor hinzufügen

Beispiel für ein hypothetisches Baustellen-Topic:

```python
from scene_pipeline.extraction.helpers import update
from scene_pipeline.types import BagMessage, ChannelUpdate


class RoadworksExtractor:
    """Liest Baustellenmeldungen.

    Args:
        Keine.
    """

    topics = ("/custom/roadworks",)
    provides = ("roadworks.status",)

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Übertrage eine Meldung in den internen Datenkanal.

        Args:
            message: Decodierte ROS-Nachricht mit einem booleschen active-Feld.

        Returns:
            Ein Update mit dem gemeldeten Baustellenstatus.
        """
        return (
            update(
                "roadworks.status",
                message,
                {"active": bool(message.data.active)},
            ),
        )
```

Das Topic und seine Felder sind ein Schnittstellenbeispiel und müssen zum
tatsächlichen ROS-Schema passen.

Registrierung:

```python
from scene_pipeline.extraction.registry import default_registry
from scene_pipeline.io.camera import CameraInfoExtractor

registry = default_registry()
registry.register(RoadworksExtractor())

# Bei einer selbst übergebenen Registry erfolgt diese Ergänzung nicht automatisch.
if config.camera_info_topic:
    registry.register(CameraInfoExtractor(config.camera_info_topic))
```

Der neue Kanal erreicht automatisch `StateStore` und aktive Fenster.
Trigger und Analyse können ihn aus dem Zustand lesen.

Das bedeutet nicht, dass er automatisch eine neue Relevanzentscheidung oder
ein JSON-Feld erzeugt. Diese Interpretation muss in der jeweiligen Regel,
Analyse oder Ausgabe ausdrücklich ergänzt werden.

### 16.2 Einen Trigger mit eigenen Hyperparametern hinzufügen

```python
from dataclasses import dataclass

from scene_pipeline.types import EvaluationContext, TriggerResult
from utils.validation import positive


@dataclass(frozen=True)
class RoadworksConfig:
    """Einstellungen für die Baustellenregel.

    Args:
        max_age_s: Höchstalter einer dynamischen Baustellenmeldung in Sekunden.
    """

    max_age_s: float = 0.5

    def __post_init__(self) -> None:
        """Prüfe die Parameter.

        Returns:
            None. Ungültige Werte lösen ValueError aus.
        """
        positive("max_age_s", self.max_age_s)


class RoadworksTrigger:
    """Prüft einen gemeldeten Baustellenstatus.

    Args:
        config: Parameter zur Datenfrische.
    """

    name = "roadworks"
    requires = ("roadworks.status",)

    def __init__(self, config: RoadworksConfig):
        """Speichere die Einstellungen.

        Args:
            config: Validierte Triggerparameter.

        Returns:
            None.
        """
        self.config = config

    def evaluate(self, context: EvaluationContext) -> TriggerResult:
        """Prüfe die aktuell verfügbare Baustellenmeldung.

        Args:
            context: Zustand zum aktuellen Auswertungszeitpunkt.

        Returns:
            Szenenbezogenes Ergebnis ohne Objektanker.
        """
        item = context.state.get("roadworks.status", self.config.max_age_s)
        if item is None:
            return TriggerResult(self.name, "unknown")
        status = "true" if item.data["active"] else "false"
        return TriggerResult(self.name, status)
```

Einbindung als zusätzliche Alternative:

```python
from scene_pipeline.trigger.base import TriggerGroup, build_trigger_groups

groups = (
    *build_trigger_groups(config),
    TriggerGroup(
        name="roadworks_event",
        operator="all",
        triggers=(RoadworksTrigger(RoadworksConfig(max_age_s=0.5)),),
    ),
)

pipeline = ScenePipeline(
    config,
    registry=registry,
    trigger_groups=groups,
)
```

Die Beispiele bauen auf den Definitionen aus den vorherigen Abschnitten auf.
Für eine dauerhafte Standardregel wird die Initialisierung in
`build_trigger_groups` ergänzt. Soll ihre Konfiguration aus YAML kommen,
müssen auch `PipelineConfig` und `load_config` die neue Parametergruppe kennen.
Es gibt keine automatische Plugin-Erkennung.

### 16.3 Analyse und Ausgabe erweitern

Für eine neue Fachinformation sind die Schritte:

1. Extraktor registrieren und Kanal definieren.
2. Daten im Trigger oder in `EgoPathAnalyzer` beziehungsweise einem von ihm
   aufgerufenen Analysemodul auswerten.
3. Ergebnis bei Bedarf in `AnalysisResult` ergänzen.
4. `SummaryBuilder` und `scene.schema.json` für neue JSON-Felder anpassen.
5. Einen Plothelfer ergänzen, falls die Information dargestellt werden soll.

Zusätzliche Extraktoren und Trigger können bereits von außen übergeben werden.
Ein beliebiger Analyzer wird aktuell nicht über einen eigenen
Konstruktorparameter injiziert: `ScenePipeline` erstellt `EgoPathAnalyzer`.
Eine austauschbare Analyzer-Schnittstelle wäre eine mögliche spätere Erweiterung.

### 16.4 Kameraboxen und LLM-Anbindung

Für Bounding-Boxen im Bild bietet sich ein eigenes Projektionsmodul an.
Es benötigt Objektgeometrie zum Bildzeitpunkt, TF zum optischen Kameraframe,
passende Kalibrierung sowie die tatsächliche Bildskalierung und Verzerrung.
`CameraInfoExtractor` und die TF-Kanäle liefern dafür Grundlagen, ersetzen
aber nicht die Prüfung ihrer zeitlichen und geometrischen Zusammengehörigkeit.

Die [LLM-Pipeline](../llm_pipeline/ARCHITEKTUR.md) verarbeitet gespeicherte Samples
bereits mit vier Python-Templates und den bestehenden Qwen-/Gemma-Wrappern.
System-Prompts und Aktionssets sind versionierte Ressourcen. Modellantworten
und neutrale Gegenüberstellungen mit manueller Ground Truth werden unter
`sample_.../llm_runs/<run_id>/` gespeichert. Der SampleWriter selbst bleibt
für den Szenenexport zuständig.

## 17. Performance: Was bereits eingespart wird

| Maßnahme | Wirkung |
|---|---|
| Topic-Auswahl vor der fachlichen Verarbeitung | Nicht benötigte Topics werden nicht als fachliche Nachrichten verarbeitet. |
| Geordneter Generator statt vollständiger Nachrichtenliste | Die Aufnahme muss nicht komplett im RAM liegen. |
| Gemeinsame decodierte Nachricht für mehrere Extraktoren | Keine zusätzliche Decodierung pro Consumer. |
| NumPy-Arrays und boolesche Masken | Viele geometrische Prüfungen erfolgen gesammelt. |
| Aktueller Kanalzustand plus begrenzte Geschwindigkeitshistorie | Keine dauerhafte Sammlung aller Zwischenzustände. |
| Geteilte Array-Payloads in Beobachtungsfenstern | Überlappende Episoden kopieren nicht sämtliche numerischen Daten. |
| Komprimierter Kameracache | Pixeldecodierung erfolgt erst für bestätigte Samples. |
| Ein Analyseergebnis für JSON und beide Plots | Semantische Ergebnisse werden gemeinsam verwendet. |
| Zwischengespeicherter JSON-Schema-Validator | Das Schema wird nicht für jedes Objekt neu kompiliert. |

Die Pipeline ist trotzdem nicht vollständig vektorisiert. Prognosepfade,
TF-Ketten, Marker, einzelne Orientierungen und Episoden benötigen teilweise
Schleifen. Plotly-Figuren und HTML-Dateien können vergleichsweise viel Speicher
und Laufzeit beanspruchen.

Auch `pipeline.events` wird während eines Laufs als Liste gesammelt.
Bei sehr langen Aufnahmen kann ein inkrementeller Ereignisexport sinnvoll
werden. Viele gleichzeitig aktive Episoden erhöhen den Speicherbedarf der
Fensterreferenzen.

Vor weiteren Optimierungen sollte gemessen werden, ob Decodierung,
Geometrieprüfung, Bildverarbeitung oder Ploterstellung die Laufzeit bestimmt.
Die bloße Anzahl definierter Klassen ist dafür kein ausreichender Maßstab.

## 18. Tests und Fehlersuche

Vorhandene Tests ausführen:

```bash
PYTHONPATH=src python -m unittest discover -s src/scene_pipeline/tests -v
```

Die Tests prüfen unter anderem:

- zeitlich geordnetes Lesen mehrerer Dateien;
- exakte Nanosekunden und TimeFrame-Grenzen;
- TF-Ketten und Marker-Lebensdauer;
- Stillstandshistorie bei Lücken und doppelten Nachrichten;
- Triggerverknüpfung und Bindung an dieselbe Objekt-ID;
- Bestätigung, Abbruch, Wiederfreigabe und Aufnahmeende;
- Auswahl zulässiger Kamerabilder;
- neue Kanäle und benutzerdefinierte Trigger;
- vollständige Samples, JSON-Prüfung und Schutz vor Überschreiben.

### Warum entsteht kein Sample?

| Beobachtung | Wo nachsehen? |
|---|---|
| Keine gestartete Episode | Triggerparameter, vorhandene Topics, frische Ego-/Objektdaten und TF prüfen. |
| `cancelled` | Bedingung oder Objektanker war vor Ablauf der Dauer nicht mehr erfüllt. |
| `incomplete` | Daten wurden unbekannt oder die Aufnahme endete zu früh. |
| `confirmed`, dann `sample_skipped` | Kein zulässiges Kamerabild bei erforderlicher Kamera. |
| Keine erneute Ausgabe trotz anhaltender Blockade | Erwartetes Verhalten: eine Ausgabe pro bestätigter Episode bis zur Wiederfreigabe. |
| Spur- oder Ampelfelder sind `null` | Zugehörige Kartenbeziehung oder belastbare Beobachtung fehlt. |
| Nur wenige Objekte im JSON | Export enthält ausschließlich relevante aktuelle Objekte; unsichere Auswahlen sind als Qualitätsinformation dokumentiert. |
| `FileExistsError` beim Export | Neues Ausgabeziel verwenden; vorhandene Samples werden geschützt. |

`events.jsonl` erklärt die Episodenübergänge.
`manifest.json` erklärt bei ausgegebenen Samples deren Herkunft und Einstellungen.
Wenn noch kein Sample existiert, stehen Laufmetadaten auch an
`pipeline.run_metadata` und Ereignisse an `pipeline.events` zur Verfügung.

## 19. Aktueller Funktionsumfang und Grenzen

Bereits implementiert sind Streaming aus MCAP, fachliche Extraktoren,
zustandsabhängige Triggergruppen, Beobachtungsfenster, geometrische Relevanz,
strukturierter JSON-Export, Kameraauswahl und zwei interaktive statische Plots.

Noch gesondert zu ergänzen sind:

- ein konkreter Kartenimport mit belastbarer Spur- und Ampelzuordnung;
- eine fachliche Prüfung von Spurwechsellegalität und sicheren rückwärtigen Lücken;
- Bildprojektion von Objektboxen und visuelle Aktivitätserkennung;
- fachliche Qualitäts-KPIs für die bereits angebundene LLM-Pipeline;
- eine zeitliche Plotanimation;
- gegebenenfalls einheitliche Szenenzusammenführung bei mehreren gleichzeitigen Triggerankern.

Die Extraktion erhält viele Detailfelder der unterstützten Nachrichten,
ist aber kein verlustloses Archiv sämtlicher ROS-Topics. Der Standard-JSON-Export
ist eine bewusst ausgewählte Beschreibung des Entscheidungskontexts.

## 20. Anschluss an die LLM-Pipeline

```mermaid
flowchart LR
    Sample[SampleBuilder: SampleData und LLMSample] --> Writer[SampleWriter]
    Writer --> Loader[SampleLoader]
    Loader --> Prompts[PromptBuilder und Python-Templates]
    Resources[System-Prompt und Aktionsset] --> Prompts
    Prompts --> Models[ModelRunner: pro Modell alle Prompts]
    Models --> Compare[Validation: Gegenüberstellung]
    GT[Manuelle Ground Truth] --> Compare
    Compare --> Review[Markdown-Review]
```

Der Einstieg ist `python -m llm_pipeline prepare` für die Eingabevorbereitung
und `python -m llm_pipeline run` für Modellläufe. Beide verwenden gespeicherte
Samples; ein erneuter Bag-Replay ist nicht erforderlich.
Konkrete Befehle stehen in [LLM Pipeline README](../llm_pipeline/README.md).
Die Datenverträge, Erweiterungspunkte und Modell-Lebenszyklen stehen im
zusätzlichen [Architektur-Dokument](../llm_pipeline/ARCHITEKTUR.md).
