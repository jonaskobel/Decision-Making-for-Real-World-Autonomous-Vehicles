# Snapshot-Fusion für den LLM-Input

## Einstieg

Bestehende Dateien bleiben unverändert. Neu sind dev/llm_feature_extraction_snapshot.py
als Skript und dev/llm_feature_fusion_walkthrough.ipynb als interaktiver Einstieg.

Vom Repository aus, in der bestehenden Python-Umgebung:

~~~bash
PYTHONPATH=src python dev/llm_feature_extraction_snapshot.py \
  --scene scene2 \
  --end "2026-06-17 08:04:41.623580789+00:00" \
  --output dump/scene2_snapshot_01
~~~

Alternativ: --scene scene1 --snapshot-s 27.2. Relative Zeit zählt ab dem frühesten
MCAP-Log-Zeitstempel aller Szenendateien, nicht ab dem ersten Tracking-Sample.
--bag a.mcap b.mcap ersetzt den Szenenalias.
--scenes-config scenes/scenes.yml überschreibt den vorhandenen rechnerabhängigen Standardpfad.
Das Zielverzeichnis muss neu sein: keine vorhandenen Exporte werden überschrieben.
Ein unterbrochener Export kann ein unvollständiges Verzeichnis hinterlassen;
für den nächsten Lauf einen neuen Namen verwenden.

## Python-API

~~~python
from data_pipeline.scene_loader import load_scene
from data_pipeline.snapshot_fusion import extract_llm_snapshot
from data_pipeline.fusion import FusionConfig

scene = load_scene("scene2", description=False)
run = extract_llm_snapshot(
    scene.paths,
    end_time="2026-06-17 08:04:41.623580789+00:00",
    duration_s=5,
    history_s=0,             # z.B. 20 für zusätzlichen Vorlauf
    config=FusionConfig(
        max_age_s=0.3,
        match_radius_m=2.0,
        ambiguity_margin_m=0.75,
        corridor_half_width_m=1.5,
        stationary_speed_mps=0.3,
        lookahead_m=40.0,
        max_objects=None,
    ),
    output_dir="dump/scene2_snapshot_01",
)
all_objects = run.fusion.all_objects
llm_input = run.fusion.llm_input
rgb = run.window.camera_rgb  # H × W × 3, uint8, RGB oder None
print(run.paths)
~~~

Getrennte Inspektion ohne Dateiausgabe:
load_snapshot(...) → fuse_snapshot(window, config) → export_snapshot(...).

| Datei | Inhalt |
|---|---|
| all_objects.json | Alle Tracks des letzten frischen Tracking-Samples, auch irrelevante |
| llm_input.json | Relevante Objekte, Ego, Kontrolle, Ampelbeobachtungen, Unbekannte, Qualität |
| fusion_debug.json | Akzeptierte/verwor­fene Marker-Zuordnungen, Schwellen, Topic-Qualität |
| front_camera.png | Letztes Frontcenter-Bild im Hauptfenster, RGB; entfällt bei fehlendem Bild |

all_objects ist keine Vereinigung aller jemals im Fenster gesehenen Objekte.
Historische, am Snapshot nicht mehr vorhandene Tracks werden nicht als aktuelle
Hindernisse ausgegeben. O1/O2 sind lokale Snapshot-Aliase; track_id ist die
vollständige UUID für zeitübergreifende Zuordnung.

## Geladene Topics

Die Auswahl steht zentral in fusion.TOPICS. Nur vorhandene Topics werden
dekodiert; fehlende stehen in data_quality.missing_topics.

| Alias / Topic | Verwendung |
|---|---|
| ego: /localization/kinematic_state | Position, planare Geschwindigkeit, Stillstandsverlauf |
| tracks: /perception/object_recognition/tracking/objects | UUID, Klasse, Pose, Footprint, Geschwindigkeit, Verlauf |
| mode: /control/vehicle_cmd_gate/operation_mode | Operation Mode am Command Gate |
| gate: /control/current_gate_mode | AUTO-/EXTERNAL-Kommandopfad |
| gear: /vehicle/status/gear_status | DRIVE/REVERSE/PARK usw. aus GearReport |
| reference: /planning/path_reference/static_obstacle_avoidance | Endlicher Referenz-Fahrkorridor |
| cruise: …/obstacle_cruise_planner/debug/marker | Stop-, Follow- und Slow-down-Ziele |
| avoidance: …/behavior_path_planner/info/static_obstacle_avoidance | Avoidance-/Unavoidable-/Stop-Ziele und Textgründe |
| signals: /perception/traffic_light_recognition/traffic_signals | Beobachtete Signalgruppen |
| camera: /edgar/sensor/camera/basler/frontcenter/image_resized_compressed | Letztes RGB-Bild |

Volle Marker-Topic-Namen stehen im Modul. Namespaces sind die in EDGAR
verwendeten Debug-Schnittstellen, keine versionsübergreifend garantierte API.
Beim Wechsel des Autoware-Builds erneut prüfen. Keine Pointclouds, Video,
redundanten Kameras oder ML-Modelle werden geladen.
Diagnostik, Trajektorien-Residuals und Kollisionsprädiktion sind separate,
hier noch nicht implementierte Erweiterungen.

## Zeit und Frames

- end_time=t, duration_s=5 lädt das halboffene Log-Zeitfenster [t−5 s, t).
- Extra-Historie erweitert nur den Beobachtungsbereich nach hinten.
  Das Kamerabild muss weiterhin aus dem Hauptfenster stammen.
- Zustand: letztes aufgezeichnetes Sample vor t, niemals ein zukünftiges.
  Standardmäßig maximal 0,3 s alt.
- Physikalische Zustände brauchen frische Log- und Header-Zeit.
  Operation Mode/Gate/Gear werden nach Empfang im Bag geprüft; Statusstempel
  können einen früheren Zustandswechsel repräsentieren. Policy und beide
  Alter stehen im Qualitätsbefund. Das ist keine Sensorlatenzmessung.
- MarkerArray hat keinen gemeinsamen Header. Jeder ausgewählte Marker wird
  zusätzlich auf Header-Alter, Frame und Lifetime geprüft.
- Geometrie nur in identischen, nicht leeren Frames. Keine TF-Transformation
  oder Bewegungsinterpolation in dieser Version. Bei map/base_link-Abweichung
  bleibt Geometrie unbekannt.
- Marker liefern positive Hinweise aus dem letzten frischen Batch.
  DELETE/DELETEALL werden innerhalb dieses Batches respektiert.
  Kein vollständiger inkrementeller RViz-Zustand wird rekonstruiert.
  Ein fehlender Marker beweist nicht, dass der Planner das Objekt ignoriert.

## Relevanzselektion

1. Letztes frisches Tracking-Sample als vollständige Kandidatenmenge.
2. Planner-Marker räumlich mit Track-Zentren verbinden.
   Marker-ID ist NICHT Track-UUID. Nächster Track innerhalb 2 m;
   Distanzvorsprung vor zweitem Kandidaten muss größer als 0,75 m sein.
   Mehrdeutige/doppelte Zuordnungen desselben Namespace werden verworfen
   und protokolliert. Positionsmatching bleibt eine Heuristik.
3. Ego auf Referenzpfad projizieren. Korridor vom Ego-Projektionspunkt bis
   höchstens 40 m vorwärts, Halbbreite 1,5 m. Footprint-Überlappung prüfen.
   Zylinder werden konservativ polygonal approximiert. Unbekannte
   Orientierung führt bei Box/Polygon nicht zu behaupteter Überlappung.
4. Ein konservativer Kreis um das Objekt erhält zusätzliche Kandidaten,
   behauptet aber keine tatsächliche Korridorbelegung.
5. Fehlt der Referenzpfad, werden standardmäßig Objekte innerhalb 40 m als
   Nähe-Kandidaten behalten. Das kann bewusst viele Objekte einschließen,
   auch seitlich/hinter dem Ego. retain_nearby_without_reference=False
   deaktiviert dies.
6. Reihenfolge: Planner-Stopziel, Footprint-Überlappung, konservativer
   Korridorkandidat, sonstige Planner-Markierung, reine Nähe.
   max_objects begrenzt optional die LLM-Liste; Auslassungen werden gezählt.
   Mehrdeutige Blocker werden durch Kürzung nicht fälschlich eindeutig.

distance_m: Zentrum–Ego-Referenzpunkt, kein Stoßfängerabstand.
speed_mps: nichtnegative planare Norm, nicht relativ oder vorzeichenbehaftet.
Ein entgegenkommendes Auto erhält nicht allein deshalb −10 m/s.
blocks_ego_corridor: Footprint schneidet Referenzkorridor; kein Beweis einer
vollständig blockierten Spur/Route. Pfadabstände sind keine Lanelet-Zuordnung.

stationary_for_s: beobachtete Zeit mit Geschwindigkeit ≤0,3 m/s und dazu
passendem Tracking-Stationary-Flag. Widerspruch ergibt null; der numerisch
beobachtete Niedriggeschwindigkeits-Verlauf bleibt separat verfügbar.
Lücken unterbrechen die Messung. *_is_lower_bound kennzeichnet am Anfang
abgeschnittene Beobachtungen. Auch bei beobachtetem Zustandswechsel gilt
die Abtastauflösung, keine exakte physikalische Stillstandsgrenze.

observed_track_gap_count zählt Verschwinden/Wiederauftauchen derselben UUID
bei ansonsten weiterlaufendem Stream: kein Nachweis eines Wahrnehmungsfehlers
und keine Erkennung unbekannter ID-Wechsel.

ego_waiting misst niedrige Ego-Geschwindigkeit, nicht deren Ursache.
blocking_objekt (Schreibweise aus dem gewünschten Schema) wird nur für
genau ein zugeordnetes Planner-Stopziel bei stehendem Ego und ausgewähltem
autonomen Kommandopfad ausgefüllt. Planner-Hinweis, kein Kausalitätsbeweis.

## Absichtlich unbekannte Informationen

| Information | Benötigte Evidenz / Erweiterung |
|---|---|
| Route-Richtung, Spuranzahl, ego_lane/oncoming_lane | Lanelet2-Karte, Mission Route, räumliche Zuordnung |
| left_lane_available / legal_for_ego | Routing graph, Markierungen, Verkehrsregeln |
| rear_gap_safe / predicted_conflict | Prädizierte Bewegungen, Ego-Manöver, zeitliche Kollisionsprüfung |
| Ego-Ampel go/stop und Stoplinienabstand | Signalgruppen–Lanelet–Route-Zuordnung; Grün allein reicht nicht |
| Warnblinker, Tür offen, Ladetätigkeit | Separates geerdetes VLM-/Vision-Modul |
| 20/30 s Stillstand aus ausschließlich 5 s Daten | Längerer tatsächlich aufgezeichneter Vorlauf |

JSON enthält Zahlen, Booleans und null, keine Strings wie "20s" oder "null".
Activity-Cues werden als not_evaluated markiert. Fehlende/alte Tracks ergeben
eine leere Liste plus Qualitätsbefund, keine Freigabe.

## Geschwindigkeit und Tests

Ein gefilterter sequenzieller Durchlauf über die Szenendateien. Kamera:
nur letzte komprimierte Aufnahme behalten, genau diese einmal RGB-dekodieren;
kein MP4-Encoding, keine GPU. Marker werden vor der bestehenden
Feature-Projektion auf relevante Namespaces reduziert; der MCAP-Decoder
muss die Nachricht trotzdem dekodieren. Verlauf bleibt für Nachvollziehbarkeit
im RAM. Größerer Vorlauf und mehr Objekte erhöhen Aufwand.
Offline-Prototyp ohne Echtzeitgarantie.

~~~bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest discover -s tests -v
~~~

Tests erzeugen kleine echte MCAP-Dateien und synthetische Tracks für
Zeit-/Frame-Gates, Marker-Ambiguität, Löschungen, Stationarität, Lücken,
Geometrie, JSON-null, Nichtüberschreiben, mehrere Bags, RGB und eine Dekodierung.
Schwellen sind Forschungsparameter, keine validierten EDGAR-Sicherheitsgrenzen.
Das Modul gibt keine Fahrbefehle aus.
