# Hinweise auf Fahrerübernahme in den Rosbags

Datum: 14.11.2026. Task: ROS-CONTROL-ANALYSIS. Modus: read-only Analyse der
Aufnahmen und bestehenden Pipeline; ausschließlich neue Analyseartefakte.
Koordinator: Hauptagent; unabhängige Analyse der 2025-Dateien: code_analyst
`bag_evidence_2025`. Keine Produktivänderung, kein Implementierungsauftrag.

## Umfang und Zeitbasis

Untersucht wurden die **vier in `scenes/scenes.yml` registrierten Szenen**:
`scene2.1`, `scene2.2`, `countscen1.1`, `countscen1.2`. Die lokalen Dateinamen
lauten `scen2.1`/`scen2.2`. Keine Aussage über alle weiteren Aufnahmen auf dem
externen Laufwerk. Die Szenen wurden über ihre tatsächlichen MCAP-Dateien gelesen.

Alle relativen Zeiten beziehen sich auf die **früheste MCAP-log_time aller
Dateien derselben Szene**, nicht auf den Namen der ursprünglichen Gesamtaufnahme
und nicht auf einen einzelnen Dateiteil. Werte sind erste beobachtete Meldungen;
physische Eingriffszeiten sind damit nicht nanosekundengenau bestimmt.
`source_ns` und `log_ns` bleiben in den Rohbefunden getrennt. Bei den
OperationModeState-Meldungen kann der stamp den letzten Zustandswechsel
bezeichnen und deutlich älter als die wiederholte gate-Meldung sein.

| Szene | Szenenbeginn, Unix ns | Dauer s |
| --- | --- | --- |
| scene2.1 | 1781682442231018722 | 44.167959377 |
| scene2.2 | 1781683471552908657 | 41.704407692 |
| countscen1.1 | 1757408435383044402 | 21.494025867 |
| countscen1.2 | 1757422032297339681 | 57.978742057 |

## Belegte Signale

- `/vehicle/status/control_mode`, `autoware_vehicle_msgs/msg/ControlModeReport`:
  eingebettetes Schema definiert AUTONOMOUS=1, AUTONOMOUS_STEER_ONLY=2,
  AUTONOMOUS_VELOCITY_ONLY=3, MANUAL=4, DISENGAGED=5, NOT_READY=6.
- `/system/operation_mode/state`, `/api/operation_mode/state` und
  `/control/vehicle_cmd_gate/operation_mode`, `OperationModeState`:
  STOP=1, AUTONOMOUS=2, LOCAL=3, REMOTE=4; zusätzlich
  `is_autoware_control_enabled` und `is_in_transition`.
- `/control/current_gate_mode`: AUTO=0, EXTERNAL=1.
- `/api/autoware/get/engage`: Freigabe, kein alleiniger Nachweis autonomen Fahrens.
- `/edgar/can/gateway_states`: korrelierte Zustandswechsel vorhanden; das Schema
  liefert für die int8-Felder keine Enum-Semantik. Keine unbelegte Dekodierung.
- `/edgar/can/steering_vw`: Lenkradmoment, Lenkradwinkel und Winkelgeschwindigkeit;
  `/edgar/can/powertrain1`: unter anderem `throttle_pedal_pos` in den 2025-Bags.
  Diese Signale sind ergänzende Indizien, ohne validierte Schwellen kein eigener
  Übernahmedetektor.

**Achtung:** Der Zahlenwert 4 bedeutet im ControlModeReport MANUAL, im
OperationModeState hingegen REMOTE. Die beiden Ebenen dürfen nicht vermischt werden.

## Tatsächliche Befunde

### countscen1.1: expliziter MANUAL-Abschnitt

- Letzter AUTONOMOUS-Bericht vor Übernahme: +4.335739592 s,
  log_ns=1757408439718783994.
- Erster MANUAL-Bericht: **+4.385619922 s**,
  log_ns=1757408439768664324. Der beobachtete Statuswechsel liegt zwischen diesen
  Berichten, also in einem Fenster von ca. 49.88 ms, ohne Transportlatenzmodell.
- Letzter MANUAL-Bericht: +11.585484421 s.
- Erster erneuter AUTONOMOUS-Bericht: **+11.635613066 s**,
  log_ns=1757408447018657468. Auch dieses Ende ist abgetastet.
- Zeitnaher CAN-Wechsel bei +4.385355 s: si_state/vi_state/ai_state jeweils 2→1,
  gw_state 6→8. Bestätigung durch Korrelation; keine eigenständige Enum-Deutung.
- 242 `/control/command/control_cmd`-Nachrichten wurden während des gemeldeten
  MANUAL-Abschnitts weiterhin aufgezeichnet.

Damit ist ein Wechsel auf manuelle Fahrzeugkontrolle aufgezeichnet. Welche Person
welches Bedienelement zuerst betätigte, lässt sich aus dem Status allein nicht beweisen.

### countscen1.2: bereits manuell im Ausschnitt

Alle 1160 Fahrzeugmodusmeldungen sind MANUAL. Erste Meldung bei +0.008359277 s,
letzte bei +57.958342934 s. Der Beginn der Übernahme ist im Ausschnitt nicht
beobachtbar; er liegt davor oder in der kurzen Lücke vor der ersten Statusmeldung.
Es gibt 1933 weiter publizierte Steuerbefehle im manuell gemeldeten Zeitraum.
Die Nachrichtenzuordnung verwendet jeweils die letzte vorausgehende Modusmeldung
anhand absoluter MCAP-log_time, über Dateigrenzen hinweg.

### scene2.1 und scene2.2: REMOTE/EXTERNAL statt direktem MANUAL

Fahrzeugmodus in scene2.1: alle 883 Meldungen AUTONOMOUS=1;
in scene2.2: alle 834 Meldungen AUTONOMOUS=1. Die ausgewerteten
OperationModeState-Meldungen behalten `is_autoware_control_enabled=true`.
Trotzdem wird zeitweise REMOTE=4 mit EXTERNAL-Gate gewählt:

| Szene | REMOTE, Übergang beginnt s | REMOTE, Übergang beendet s | erster nachfolgender STOP-Übergang s |
| --- | --- | --- | --- |
| scene2.1 | 12.222280230 | **12.422320508** | 14.022364015 |
| scene2.1 | 18.122227947 | **18.322256563** | 35.022146453 |
| scene2.2 | 12.300436000 | **12.500329610** | 14.100518461 |
| scene2.2 | 17.500574811 | **17.700488175** | 33.200479241 |

Zeitpunkte stammen aus `/system/operation_mode/state`; API-Topic bestätigt sie
mit geringem Empfangsversatz. Gate-Meldungen folgen ebenfalls mit Versatz:
scene2.1 EXTERNAL ab +12.306172145 / +18.206206285 s;
scene2.2 ab +12.384424914 / +17.584163966 s.
Diese sind verschiedene Publikationen, keine widersprüchlichen Zeitbasen.

Der erste Wechsel aus dem zuvor gemeldeten autonomen Betriebsmodus ist bereits
STOP, in scene2.1 bei +11.522242917 s und scene2.2 bei +12.100641791 s.
Das ist eine Deaktivierung autonomen Betriebs, aber noch kein Beleg für
Fahrersteuerung. Der autonome Modus kehrt am Ende bei +35.322281519 s bzw.
+33.500246509 s zurück.

Die belastbare Aussage ist die Auswahl einer externen/REMOTE-Befehlsquelle.
Direkte Fahrerübernahme über Lenkrad/Pedale ist in diesen beiden Ausschnitten
nicht durch MANUAL belegt. Es wurden in der Topic-Inventur keine gesonderten
Joystick- oder Remote-Steuerbefehle gefunden, mit denen sich der tatsächliche
Bediener oder das konkrete Eingabegerät identifizieren ließe.

## Einordnung durch Primärdokumentation

Autoware Foundation, **Operation mode**, laufende Dokumentation `main`,
[Quelle](https://docs.autoware.org/main/design/autoware-architecture-v1/interfaces/ad-api/features/operation_mode/),
abgerufen 14.11.2026: direkte Fahrzeugsteuerung über Lenkrad/Pedale und die
Befehlsquellenauswahl innerhalb der Autoware-Kontrolle sind getrennte Ebenen.
LOCAL und REMOTE sind zusätzliche Bedienmodi unter Autoware-Kontrolle.

Autoware Foundation, **autoware_operation_mode_transition_manager**, laufende
Dokumentation `latest`,
[Quelle](https://autowarefoundation.github.io/autoware_universe/latest/control/autoware_operation_mode_transition_manager/),
abgerufen 14.11.2026: bei `is_in_transition=true` ist die Übergabe noch nicht
abgeschlossen. Deshalb weist die Tabelle Übergangsbeginn und Abschluss separat aus.
Die genaue Softwareversion der aufgezeichneten Fahrzeugadapter ist nicht ermittelt;
Enum-Zuordnungen stammen unmittelbar aus den eingebetteten Bag-Schemas.

## Folgerung für die bestehende Pipeline

Das aktuelle `EgoExtractor`-Wiring in
`src/scene_pipeline/extraction/ego.py:63` extrahiert Bewegung, Gang und
Trajektorie, aber keinen dieser Kontrollstatus. Das Standardregister in
`src/scene_pipeline/extraction/registry.py` ergänzt keinen Kontrollmodus-Extractor.
Die vorhandenen Samples beantworten daher die Übernahmefrage nicht automatisch.

Für eine spätere Annotation wäre die getrennte Erfassung von Fahrzeugmodus,
Betriebsmodus, Autoware-Kontrollfreigabe und Übergangsflag sinnvoll. Einfache
Regeln wie „control_mode=AUTONOMOUS bedeutet autonomer Planer fährt“ oder
„Steuerbefehle vorhanden bedeutet Stack fährt“ sind durch diese Messungen
widerlegt. Fehlende Statusdaten müssen unbekannt bleiben. Nicht implementiert.

## Tatsächlich ausgeführte Prüfungen und Artefakte

- MCAP-Summaries aller 17 Dateien der vier Szenen gelesen; relevante eingebettete
  Schemata und Nachrichtenzahlen gespeichert in [schemas-and-inventory.json](schemas-and-inventory.json).
- Selektierte Zustandsnachrichten aller vier lokalen 2026-Dateien vollständig
  dekodiert, dateiübergreifend nach log_time zusammengeführt; Wechsel,
  Quellzeitstempel, Zähler und maximale Meldungsabstände extrahiert:
  [local-2026-evidence.json](local-2026-evidence.json).
- Unabhängiger Analyst hat die 2025-Status-, CAN- und Steuersignale geprüft:
  [split-2025-evidence.json](split-2025-evidence.json).
- Ausgeführte Reader: `/opt/miniconda3/envs/dl/bin/python
  /private/tmp/inspect_control_modes.py` und entsprechender Reader des Analysten.
  Kopien: [inspect_local_modes.py](inspect_local_modes.py),
  [inspect_split_modes.py](inspect_split_modes.py). Die Skripte lesen Originalpfade
  und schreiben ihre Rohbefunde nach `/private/tmp`.
- Keine Produktivtests ausgeführt: keine Produktivdateien geändert. Grenzen:
  vier Szenen, Statusmeldungen statt physisch instrumentierter Fahrerhandlungen,
  unbekannte fahrzeugspezifische CAN-Enums und Adapterimplementierung.
