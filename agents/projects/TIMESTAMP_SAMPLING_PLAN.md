# Plan: ein weiteres Scene-Sample zu einem expliziten Zeitpunkt

**Stand: 12. November 2026. Status: Planung, noch nicht implementiert.**

## 1. Anwendungsfall und Ziel

Die bestehende Pipeline erzeugt nach einem bestätigten Trigger ein erstes Sample. Das LLM kann die Situation zu diesem Zeitpunkt berechtigt mit `WAIT` beantworten, weil entscheidende Hinweise erst später sichtbar werden. Der aufrufende Code soll anschließend einen konkreten späteren Zeitpunkt an die ScenePipeline übergeben und ein neues Sample erhalten.

Der geplante Ablauf ist:

```text
Bestätigter Trigger → erstes Sample bei t0 → LLM bewertet mit WAIT
                                              ↓
                            Aufrufer berechnet t1 = t0 + Δt
                                              ↓
                  ScenePipeline.sample_at(..., timestamp_ns=t1)
                                              ↓
                          neues Sample → erneute LLM-Bewertung
```

**`t0` bezeichnet hier den Entscheidungszeitpunkt des ersten Samples**, also `sample.data.scene["decision_time_ns"]`. Der Beginn der Trigger-Beobachtung liegt normalerweise früher und ist nicht die richtige Bezugszeit für „drei Sekunden nach dem ersten Sample“.

Die ScenePipeline entscheidet weder über `WAIT` noch über die Anzahl der Wiederholungen. Sie erhält eine Szene und einen expliziten Zeitpunkt. Ob `ABSTAIN`, `STOP` oder andere Empfehlungen eine erneute Bewertung auslösen sollen, ist eine separate Anwendungspolitik; diese Aktionen sind nicht pauschal mit `WAIT` gleichzusetzen.

## 2. Empfohlene minimale Erweiterung

Eine öffentliche Methode an der bestehenden Klasse:

```python
def sample_at(
    self,
    source,
    *,
    timestamp_ns: int,
    config_path=None,
) -> LLMSample | None:
    ...
```

Vertrag:

- `source` und `config_path` haben dieselbe Bedeutung wie bei `iter_samples()`.
- `timestamp_ns` ist ein expliziter Integer-Unix-Zeitstempel in Nanosekunden, bezogen auf dieselbe Replay-/Empfangszeit wie `decision_time_ns`.
- Der Entscheidungszeitpunkt des Ergebnisses ist exakt `timestamp_ns`, auch wenn dort keine Nachricht vorliegt.
- Alle Nachrichten mit Empfangszeit `<= timestamp_ns` werden berücksichtigt, einschließlich aller Nachrichten mit exakt derselben Zeit.
- Die Messwerte stammen aus den jeweils letzten zulässigen Beobachtungen. Es werden keine zukünftigen Messungen verwendet oder Zustände interpoliert.
- Ein neuer bestätigter Trigger ist nicht erforderlich. Ein Sample ist auch dann möglich, wenn der ursprüngliche Trigger inzwischen nicht mehr erfüllt ist.
- Rückgabe ist das vorhandene `LLMSample`, einschließlich `data`, Bild, Manifest und gegebenenfalls beiden Plots.
- Fehlt bei `require_camera=True` ein zulässiges frisches Kamerabild, ist die Rückgabe `None`, entsprechend der bestehenden SampleBuilder-Semantik.
- Ungültige Zeitangaben oder ein Zeitpunkt außerhalb des vom ausgewählten Nachrichtenstrom abgedeckten Zeitraums führen zu einem klaren `ValueError`. Fehlende/ungültige Quellen und Extraktionsfehler bleiben explizite Fehler.
- Die Methode schreibt keine Dateien. Der vorhandene `SampleWriter` bleibt für optionalen Export zuständig.

**Keine neue Klasse, kein neues Konfigurationsobjekt und keine neue Triggerart sind erforderlich.** Fachlich ändern sich vier bestehende Klassen; hinzu kommt eine kleine sprachliche Anpassung im Plotter.

## 3. Betroffene Klassen und Dateien

| Bestehende Klasse | Datei | Konkrete Änderung |
|---|---|---|
| **ScenePipeline** | [`src/scene_pipeline/pipeline.py`](../../src/scene_pipeline/pipeline.py) | `sample_at()` und einen kleinen privaten Replay-Schritt ergänzen. Aufnahme-/Topic-Vorbereitung teilen. Bestehende Extraktion für das Zeitfenster wiederverwenden. |
| **SceneWindow** | [`src/scene_pipeline/types.py`](../../src/scene_pipeline/types.py) | `event` optional machen: `EpisodeEvent | None = None`. Docstring von ausschließlich bestätigtem Fenster auf allgemeines Entscheidungsfenster erweitern. |
| **EgoPathAnalyzer** | [`src/scene_pipeline/analysis/ego_path.py`](../../src/scene_pipeline/analysis/ego_path.py) | Fehlendes Event als leere Trigger-Ankermenge behandeln. Alle anderen Auswahlregeln bleiben dieselben. |
| **SampleBuilder** | [`src/scene_pipeline/output/sample.py`](../../src/scene_pipeline/output/sample.py) | Sample-ID und Manifest für Fenster ohne Event erzeugen; Zeitpunkt-Sampling korrekt kennzeichnen. |
| **ScenePlotter** | [`src/scene_pipeline/output/plots.py`](../../src/scene_pipeline/output/plots.py) | Die Achsenbeschriftung „Ego bei Bestätigung“ zu „Ego am Entscheidungszeitpunkt“ verallgemeinern. Zeichenlogik bleibt bestehen. |

Neue Implementierungsklassen: **keine**. Ein eigener SnapshotBuilder, FollowUpManager, Scheduler, ReplaySession oder eine zweite Analysepipeline ist für diesen Schritt nicht vorgesehen.

Neue Datei für gezielte Tests: beispielsweise `src/scene_pipeline/tests/test_timestamp_sampling.py`. Die vorhandenen Tests werden als Regression weiter ausgeführt.

## 4. ScenePipeline: Ablauf und Zustandsisolation

### 4.1 Ein pausierter Trigger-Iterator muss weiterlaufen können

`iter_samples()` hält während der Iteration Zustand in `store`, `history`, `windows`, `episodes`, `camera` und den Replay-Timern. Ein direktes `_reset()` innerhalb von `sample_at()` würde einen noch offenen Iterator derselben Pipeline beschädigen.

Deshalb führt `sample_at()` den zusätzlichen Replay mit einem **lokalen Arbeitsobjekt der vorhandenen ScenePipeline-Klasse** aus. Es erhält dieselben Einstellungen, Extractor-Verdrahtung, Triggergruppen, MapProvider und Plot-Einstellung. Seine Zustandsbehälter sind neu. Das Arbeitsobjekt nutzt nur den neuen Zeitpunktpfad und führt keine Triggerbewertung aus.

Es entsteht damit keine neue Pipeline-Implementierung. Datenextraktion, StateStore, TrackHistory, CameraBuffer, Analyzer und SampleBuilder werden weiterverwendet. Der Zustand des ursprünglichen Aufrufs einschließlich `events`, `run_metadata`, Zähler und Timer bleibt erhalten.

Die heutigen Standardextraktoren und der Standard-MapProvider sind hierfür zustandslos. Die Registry wird nicht umregistriert. Bei benutzerdefinierten zustandsbehafteten Extraktoren oder Providern ist deren Wiederverwendbarkeit gesondert zu prüfen; die Planung behauptet keine vollständige Isolation beliebiger fremder Seiteneffekte. Dafür wird zunächst kein allgemeines Clone-/Factory-Framework ergänzt.

### 4.2 Gemeinsame Vorbereitung statt duplizierter Reader-Logik

Die schon vorhandene Auflösung von `source`, die Topic-Ermittlung und die Erzeugung der Aufnahme-Metadaten werden in einen kleinen privaten Helfer innerhalb `pipeline.py` ausgelagert, beispielsweise `_prepare_recording(...)`. Beide Einstiegspunkte verwenden ihn.

Der bisherige Triggerpfad behält seinen Ablauf. Nur die gemeinsame Vorbereitung wird herausgezogen; keine neue öffentliche Abstraktion wird benötigt.

### 4.3 Replay bis zum angefragten Zeitpunkt

Der Zeitpunktpfad:

1. Quelle und expliziten Zeitpunkt prüfen.
2. Mit dem vorhandenen `BagReader` ausgewählte Nachrichten chronologisch lesen.
3. Frühere Nachrichten über die vorhandene Extraktion in Zustand, Trackinghistorie und Kamerapuffer einspielen.
4. Alle Nachrichten bei exakt `timestamp_ns` vollständig verarbeiten.
5. `history.prune(timestamp_ns)` und `store.snapshot(timestamp_ns)` ausführen.
6. Ein `SceneWindow` ohne Event zusammenstellen.
7. Den vorhandenen Analyzer und anschließend den vorhandenen SampleBuilder aufrufen.
8. Reader schließen und das fertige Sample beziehungsweise `None` zurückgeben.

Zur Bereichsprüfung kann die erste Nachricht nach dem Zielzeitpunkt gelesen/decodiert werden. Sie wird **nicht** an `_consume()` übergeben und gelangt weder in Zustand noch Bildpuffer, Historie oder Plot. Vor dem ersten beziehungsweise nach dem letzten ausgewählten Nachrichtenzeitpunkt wird kein künstlicher Replay-Zeitraum erfunden. Diese Bereichsdefinition verwendet bewusst den ausgewählten Datenstrom; eine zusätzliche MCAP-weite Bounds-API ist dafür nicht nötig.

### 4.4 Zeitschranken der bestehenden Konfiguration

Für `sample_at()` ist der explizite Zeitpunkt maßgeblich. Das eventuell für den ersten Triggerlauf konfigurierte `config.timeframe` soll den Folgeaufruf nicht versehentlich abschneiden.

Das lokale Arbeitsobjekt erhält deshalb eine Konfigurationskopie mit neutralem `TimeFrame()`. Alle fachlichen Einstellungen bleiben gleich; die ursprüngliche Konfiguration wird nicht verändert. Im Manifest stehen die tatsächlich verwendeten Einstellungen. Der Zeitpunktpfad selbst begrenzt, welche Nachrichten er verarbeitet.

### 4.5 Vergangene Updates für die bestehenden Plots

Für den Plot wird ein begrenztes zurückliegendes Zeitfenster gesammelt. Zunächst wird dafür die vorhandene `config.observation_duration_s` verwendet, beispielsweise fünf Sekunden. In diesem Modus ist das ein Rückblick für die Darstellung, **keine erneut abzuwartende Trigger-Bestätigung**.

Fensterbeginn ist höchstens `timestamp_ns - observation_duration_s`, begrenzt durch den Beginn des verfügbaren Nachrichtenstroms. Früherer Kontext wird trotzdem eingelesen, damit beispielsweise statische Transformationen und die Trackinghistorie verfügbar bleiben. Nur die für das Darstellungsfenster benötigten Updates werden zusätzlich zurückgehalten.

Eine kleine interne Anpassung verhindert doppelte Extraktion:

- `_consume()` liefert die ohnehin bereits erzeugten `ChannelUpdate`-Objekte zurück.
- Die bestehende Trigger-Schleife bildet daraus weiterhin dieselbe Menge geänderter Kanalnamen.
- Der neue Zeitpunktpfad kann dieselben Updates für `SceneWindow.updates` sammeln.

Es erfolgt weiterhin genau ein Extractor-Aufruf pro verarbeiteter Nachricht. Der `WindowBuffer` des Triggerpfades muss dafür nicht erweitert oder über seine privaten Daten angesprochen werden.

## 5. SceneWindow und Objektanalyse

Das bestehende Fenster bleibt der gemeinsame Übergabetyp:

```python
@dataclass(frozen=True)
class SceneWindow:
    start_ns: int
    end_ns: int
    updates: tuple[ChannelUpdate, ...]
    final_state: SceneState
    event: EpisodeEvent | None = None
```

Trigger-Fenster besitzen weiterhin ihr echtes Event. Zeitpunkt-Fenster haben `end_ns=timestamp_ns`, den entsprechenden finalen Zustand und `event=None`.

Im Analyzer genügt für die bisher zwingende Event-Abhängigkeit:

```python
anchor_ids = () if window.event is None else window.event.result.anchors
anchors = np.isin(geometry.ids, anchor_ids)
```

Sektor, Nähebereich, Korridorüberlappung und Prognosekriterien bleiben wirksam. Die relevanten Objekte werden am neuen Zeitpunkt **neu bestimmt**. Das erste Sample oder dessen Trigger-Evidenz wird nicht als vermeintlich aktuelle Beobachtung fortgeschrieben.

Im Folgesample entsteht ohne neues Trigger-Event kein `trigger_anchor`-Label. Das ist eine korrekte Provenienzangabe. Der ursprüngliche Auslöser kann trotzdem über die anderen aktuellen Relevanzkriterien im Sample enthalten sein.

`O1`, `O2` usw. bleiben sample-lokale IDs und können später andere Tracks bezeichnen. Für eine Zuordnung zwischen Samples wird die vorhandene `manifest["object_id_map"]` verwendet. Dazu ist keine Änderung des Datenmodells notwendig.

## 6. SampleBuilder: Herkunft und deterministische IDs

Der Builder benötigt zwei kleine Fallunterscheidungen: bei der Sample-Identität und bei den Event-Metadaten.

Für Zeitpunkt-Samples beispielsweise:

```python
{
    "sampling_mode": "timestamp",
    "requested_time_ns": str(timestamp_ns),
    "observation_start_ns": str(window.start_ns),
    "trigger_time_ns": None,
    "confirmation_time_ns": None,
    "trigger_group": None,
    "trigger_anchors": (),
    "trigger_evidence": {},
}
```

`sample.data.scene["decision_time_ns"]` enthält wie bisher den tatsächlichen Entscheidungszeitpunkt und ist hier exakt der angefragte Wert. Der bestehende SummaryBuilder setzt ihn bereits aus `window.end_ns`.

Die Identität des neuen Modus berücksichtigt Modus, Zeitpunkt, Quelle und wirksame Konfiguration. Wiederholte identische Aufrufe erzeugen dieselbe Sample-ID. Für vorhandene Trigger-Samples bleiben bisherige Identitätsberechnung und Event-Metadaten erhalten, damit bestehende IDs nicht allein durch die Erweiterung wechseln.

Das ursprüngliche Trigger-Event wird nicht als „erneut bestätigt“ ausgegeben. Eine Kette aus erstem Sample und Folgesamples kann die Anwendung über deren IDs und Zeitpunkte in ihrem eigenen Laufprotokoll führen; ein zusätzliches Pflichtfeld `parent_sample_id` oder ein neuer Tracking-Manager ist für diese Erweiterung nicht nötig.

## 7. Welche Bausteine unverändert bleiben

- `EpisodeManager` und die fachlichen Trigger: Der Zeitpunktpfad verwendet deren zeitliche Bestätigung nicht.
- `WindowBuffer`: Weiterhin für echte Trigger-Episoden zuständig.
- `BagReader` und ROS-Decodierung: Bestehender chronologischer Datenstrom wird genutzt.
- `StateStore`, `TrackHistory` und `CameraBuffer`: Gleiche Zustands-, Frische- und Kausalitätsregeln.
- `SummaryBuilder`, `SampleData`, `LLMSample` und das Szenen-JSON-Schema: Dasselbe Ausgabeformat.
- `SampleWriter`: Optionaler Export des normalen `LLMSample` funktioniert weiter.
- LLM-Wrapper, Templates und Aktionsdefinitionen: Keine Änderung für den neuen ScenePipeline-Einstiegspunkt erforderlich.
- CLI und YAML-Konfigurationsschema: Zunächst keine neuen Optionen. Der benötigte Einstieg ist die Python-/Notebook-Schnittstelle.

Der Plotter benötigt nur die allgemeine Zeitbeschriftung. Zeichenfunktionen, Relevanzdarstellung und Export bleiben dieselben.

## 8. Geplanter Aufruf im Notebook

Der folgende Code zeigt die gewünschte zukünftige Schnittstelle und ist vor Implementierung noch nicht ausführbar:

```python
# initial_sample wurde regulär erzeugt und vom LLM mit WAIT bewertet.
t_next_ns = int(initial_sample.data.scene["decision_time_ns"]) + 3_000_000_000

follow_up = pipeline.sample_at(
    source=SCENE,
    timestamp_ns=t_next_ns,
    config_path=scenes_file,
)

if follow_up is not None:
    follow_up.plots["relevant"].show(renderer="notebook")
    # follow_up über den vorhandenen Prompt-/Inferenzpfad erneut bewerten.
```

Die ScenePipeline führt weder ein `sleep()` noch einen LLM-Aufruf aus. Drei Sekunden beziehen sich auf die aufgezeichnete Szene. Die reale Rechenzeit des LLM und des erneuten Replays ist eine zusätzliche Laufzeit; der Ablauf ist damit noch keine Online-Regelung mit drei Sekunden Reaktionszeit.

Für mehrere Wiederholungen berechnet der Aufrufer den nächsten Zeitpunkt jeweils aus dem zuletzt bewerteten Sample. Eine maximale Anzahl und das Ende der Aufnahme begrenzen die Anwendungsschleife. Diese Steuerung wird nicht in die Datenerzeugung eingebaut.

## 9. Gezielte Tests

| Testfall | Erwartetes Verhalten |
|---|---|
| Objekt bewegt sich bereits, Trigger ist falsch | `sample_at()` liefert bei ausreichender aktueller Evidenz trotzdem ein normales Sample. |
| Zielzeit liegt zwischen zwei Nachrichten | `decision_time_ns` ist exakt die Zielzeit; Messwerte stammen aus dem zulässigen vorherigen Zustand. |
| Mehrere Nachrichten liegen exakt auf der Zielzeit | Alle werden vor der Analyse berücksichtigt, einschließlich eines Bildes bei genau dieser Zeit. |
| Zustand oder Bild ändert sich erst nach der Zielzeit | Die Änderung beeinflusst das Sample nicht. |
| Längere Historie und statische Transformation liegen vor dem Darstellungsfenster | Vorwissen wird korrekt aufgebaut; Stillstandsdauer wird nicht allein auf die Plotlänge begrenzt. |
| Frisches Bild fehlt bei `require_camera=True` | Rückgabe `None`; kein späteres oder zu altes Bild wird als Ersatz verwendet. |
| Zielzeit ist ungültig oder liegt außerhalb des ausgewählten Replay-Zeitraums | Klarer Fehler; kein stilles Verschieben auf Anfang oder Ende. |
| Erster Trigger-Iterator pausiert während eines Zeitpunkt-Aufrufs | Anschließendes Fortsetzen liefert dieselben Trigger-Samples und Ereignisse wie ohne Zwischenaufruf. |
| Folgesample stammt aus einem Fenster ohne Event | Kein `trigger_anchor`, keine erfundene Bestätigung; korrektes Manifest. |
| Derselbe Zeitpunkt wird wiederholt angefragt | Gleiche Inhalte und deterministische ID; Export behält seine bestehende Nicht-Überschreib-Semantik. |
| Bestehende Trigger-Tests | Triggerzeit, Bestätigungszeit, Ausgabeverhalten und bisherige ID-Bildung bleiben erhalten. |

Tests mit In-Memory-Nachrichten prüfen die Zeitsemantik. Ein gezielter Test über den öffentlichen Einstieg mit kleinem MCAP beziehungsweise kontrolliertem Reader prüft Auflösung, Verdrahtung und Schließen der Dateien. Das pausierte Iterator-Szenario ist ein zentraler Regressionstest für den beschriebenen Einsatz.

## 10. Reihenfolge der Umsetzung und bewusster Umfang

1. `SceneWindow.event` optional machen und Analyzer/Builder auf diesen zulässigen Fall vorbereiten.
2. Aufnahmevorbereitung in `pipeline.py` teilen und die interne Update-Rückgabe für die einmalige Extraktion anpassen.
3. Isolierten Zeitpunkt-Replay und `sample_at()` ergänzen; normale Triggerausführung unverändert weiterführen.
4. Plotbeschriftung verallgemeinern.
5. Gezielte Zeitpunkt-/Isolationstests sowie bestehende ScenePipeline-Tests ausführen.
6. Den kurzen Notebook-Aufruf und die Bedeutung der Zeitpunkte dokumentieren.

**Erster Umfang: fünf bestehende Implementierungsdateien, eine gezielte Testdatei und Dokumentation; keine neue Implementierungsklasse.**

Der unabhängige Replay liest zunächst den benötigten Aufnahmepräfix erneut. Das kann bei langen Aufnahmen Zeit kosten, ist aber deterministisch und hält den bestehenden laufenden Triggerpfad unabhängig. Ein fortsetzbarer Reader oder wiederverwendeter Replay-Cache wäre eine spätere, separat begründete Optimierung. Er gehört wegen zusätzlicher Cursor-, Cache- und Lebensdauerregeln nicht in die minimale erste Erweiterung.
