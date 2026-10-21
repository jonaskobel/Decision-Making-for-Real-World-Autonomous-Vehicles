# `EgoPathAnalyzer.analyze()` Schritt für Schritt

Die Methode steht in [ego_path.py](ego_path.py). Sie untersucht den Zustand
**am Ende eines bestätigten Beobachtungsfensters** und bestimmt, welche Objekte
in die Szenenbeschreibung und den Relevanzplot kommen.

Die Bewegungshistorie liefert ergänzend Informationen über beobachtete
Stillstandszeiten. Die Triggerbestätigung ist zu diesem Zeitpunkt bereits
abgeschlossen; `analyze()` entscheidet nicht erneut, ob die Episode ausgelöst wird.

```python
def analyze(self, window: SceneWindow, history) -> AnalysisResult:
```

| Parameter / Rückgabe | Bedeutung |
|---|---|
| `window` | Bestätigtes Beobachtungsfenster mit Updates, Endzustand und auslösendem Ereignis. |
| `history` | Bewegungshistorie für Ego und Objekt-IDs. |
| `self.config` | Einstellungen für Datenfrische, Einflusszone, Korridor und Prognosehorizont. |
| `AnalysisResult` | Gemeinsames Ergebnis für JSON und beide Plots. |

## 1. Gemeinsame Datenbasis aufbauen

```python
context = build_context(window.final_state, history, self.config)
```

`window.final_state` enthält den bekannten Zustand zum Bestätigungszeitpunkt,
beispielsweise nach den fünf Sekunden Beobachtung. Die Objektbewertung bezieht
sich auf diesen Endzustand, nicht auf eine Zusammenfassung aller jemals im
Fenster vorhandenen Objekte.

`build_context()` prüft die Datenfrische und bereitet die Geometrie vor:

1. Objektpositionen in Ego-Koordinaten umrechnen.
2. Relative Ausrichtung, Geschwindigkeitsbeträge und Entfernungen berechnen.
3. Objektabmessungen und Gültigkeit prüfen.
4. Den aktuell bekannten geplanten Ego-Pfad auswählen.
5. Prüfen, welche Objektflächen den daraus gebildeten Korridor überschneiden.

Fehlt eine nutzbare geplante Trajektorie, wird eine gerade Fortsetzung der
Ego-Ausrichtung als gekennzeichnete Annahme verwendet.

`context` bündelt anschließend:

```text
EvaluationContext
├── state       Zustand zum Auswertungszeitpunkt
├── history     Bewegungshistorie
└── geometry    Vorbereitete Objektgeometrie oder None
```

Die Implementierung dieser Vorbereitung steht in
[state/sampling.py](../state/sampling.py).

## 2. Vorbereitete Objektgeometrie abrufen

```python
geometry = context.geometry
```

Das ist nur eine Zuweisung, keine erneute Berechnung.

`geometry` enthält zusammengehörige NumPy-Arrays:

```python
geometry.ids                # Track-ID pro Objekt: (N,)
geometry.position           # Position relativ zu Ego: (N, 3)
geometry.distance           # XY-Abstand zu Ego: (N,)
geometry.speed              # Geschwindigkeitsbetrag: (N,)
geometry.valid              # Geometrie auswertbar? (N,)
geometry.corridor_overlap   # Überschneidung mit Ego-Korridor? (N,)
```

**Index `i` bezeichnet in allen Arrays dasselbe Objekt.** Im Ego-System
bedeutet X vorwärts und Y links. Die Entfernung wird zwischen dem Ego-Pose-
Bezugspunkt und dem Objektzentrum in der XY-Ebene gemessen.

## 3. Karteninformationen abfragen

```python
map_context = self.map_provider.context(window.final_state)
```

Der Kartenanbieter kann Informationen ergänzen, beispielsweise:

- Welche Spur gehört zu Ego?
- Auf welcher Spur befindet sich ein Objekt?
- Welche Ampelgruppe gilt für Ego?
- Wie weit ist die Haltelinie entfernt?

Der standardmäßige `UnknownMapProvider` liefert dafür überwiegend unbekannte
Werte. Dieser Aufruf lädt nicht automatisch eine Karte.

Die aktuelle Schnittstelle steht in [map_context.py](map_context.py).

## 4. Ampel- und Kreuzungskontext auswerten

```python
traffic = evaluate_traffic_context(
    window.final_state, map_context, self.config.max_age_s
)
```

Hier werden aktuelle Ampelbeobachtungen, Planerhinweise und
Kreuzungsinformationen zusammengestellt.

`max_age_s` begrenzt das zulässige Alter dynamischer Informationen. Ein
Ampelzustand für Ego wird nur bei entsprechender Signalgruppenzuordnung
interpretiert. Eine Planerreferenzdistanz ist nicht automatisch die Entfernung
zu einer vermessenen Haltelinie.

Das Ergebnis fließt später in JSON und Darstellung ein.
**Dieser Schritt filtert noch keine Objekte.**

Die Auswertung steht in [traffic.py](traffic.py).

## 5. Die Einflusszone zum Zeichnen erzeugen

```python
zone = sector_polygon(
    self.config.analysis.opening_angle_deg,
    self.config.analysis.radius_m
)
```

Daraus entsteht ein Array von XY-Punkten, das den Rand des Kreissektors
beschreibt. Die Standardwerte sind:

```text
Öffnungswinkel: 100° insgesamt, also ±50° zur Ego-Ausrichtung
Radius:        60 m
```

`zone` ist die **geometrische Darstellung für den Plot**. Die Zugehörigkeit
einzelner Objekte wird erst mit `sector_mask()` berechnet.

Der sichtbare Sektor ist keine harte Grenze für die gesamte Relevanzauswahl.
Andere Auswahlregeln können auch Objekte außerhalb des Sektors berücksichtigen.

## 6. Fehlende Geometrie behandeln

```python
if geometry is None:
    return unknown_analysis(context, traffic, map_context, zone, self.config)
```

Geometrie kann beispielsweise fehlen, wenn Ego-Daten veraltet sind oder eine
benötigte Koordinatentransformation fehlt.

Dann endet der normale Analysepfad hier. `unknown_analysis()` erhält
verfügbare frische Objektbeobachtungen als unsicher, statt sie ohne Begründung
zu verwerfen. Nicht berechenbare Abstände werden später `null`.

Gibt es auch keine frischen Objektbeobachtungen, enthält das Ergebnis keine
Objektzeilen. Fehlende Gesamtgeometrie ist außerdem von einzelnen ungültigen
Objektzeilen zu unterscheiden: Letztere werden über `geometry.valid` behandelt.

## 7. Objektzentren innerhalb des Einflusssektors finden

```python
cfg = self.config.analysis

sector = sector_mask(
    geometry.position,
    cfg.opening_angle_deg,
    cfg.radius_m
)
```

`cfg` ist eine Kurzreferenz auf die Analyseparameter.

`sector` enthält einen booleschen Wert pro Objekt. Beispiel:

```text
sector = [True, False, True]
```

Objekt 0 und Objekt 2 liegen mit ihrem **Zentrum** innerhalb des Sektors.
Hier wird weder eine Blockade noch ein zukünftiger Konflikt geprüft.

`sector_mask()` und `sector_polygon()` stehen in [geometry.py](geometry.py):
Die erste Funktion prüft Punkte, die zweite erzeugt die darstellbare Fläche.

## 8. Nahe Fahrzeuge unabhängig von ihrer Richtung auswählen

```python
nearby = (
    geometry.distance <= cfg.maneuver_context_radius_m
) & np.isin(
    geometry.objects.labels, (1, 2, 3, 4, 5, 6)
)
```

Zwei Bedingungen müssen gleichzeitig erfüllt sein:

1. Abstand höchstens `maneuver_context_radius_m`, standardmäßig 30 m.
2. Klasse ist Auto, Lkw, Bus, Anhänger, Motorrad oder Fahrrad.

| Klassenwert | Bedeutung |
|---|---|
| 1 | Auto |
| 2 | Lkw |
| 3 | Bus |
| 4 | Anhänger |
| 5 | Motorrad |
| 6 | Fahrrad |

`np.isin()` prüft die Klassenzugehörigkeit. `&` verbindet die Bedingungen
**elementweise mit UND**.

Die Richtung spielt hier keine Rolle. Auch ein Fahrzeug 20 m hinter Ego
bekommt `nearby=True`. Seine konkrete Bedeutung für ein Manöver wird dabei
noch nicht geprüft. Fußgänger oder Objekte mit unbekannter Klasse können
über andere Regeln ausgewählt werden, aber nicht allein über diese Klassenliste.

## 9. Vorhandene Objektprognosen untersuchen

```python
spatial, conflicts = prediction_evidence(context, self.config)
```

Diese Funktion liefert zwei unterschiedliche Aussagen:

| Ergebnis | Bedeutung |
|---|---|
| `spatial[i]` | Mindestens ein betrachteter Prognosepunkt von Objekt `i` liegt nahe am Ego-Korridor, unter Berücksichtigung einer konservativen Objektausdehnung. |
| `conflicts[i]` | Ein möglicher zeitgleicher Konflikt wurde gefunden: `True`. Andernfalls derzeit `None`. |

Für `spatial` genügt räumliche Nähe. Die Abstandstoleranz berücksichtigt den
umschließenden Radius des Objekts und die halbe Korridorbreite.

Für einen zeitgleichen Konflikt benötigt die Funktion zusätzlich eine
brauchbare Zeitachse der Ego-Trajektorie. Sie vergleicht dann konservative
umschließende Kreise zu gemeinsamen Prognosezeitpunkten. Ein möglicher
Überlapp beweist keine garantierte Kollision.

Es werden nur bereits bekannte Prognosen innerhalb des konfigurierten
Zukunftshorizonts betrachtet. Spätere tatsächlich beobachtete Bewegungen
werden nicht nachträglich als damaliges Wissen verwendet.

**`spatial=True` kann gelten, obwohl `conflicts=None` bleibt.** Beispielsweise
verhindern wiederholte Nullzeiten in der Ego-Trajektorie einen zeitlich
abgestimmten Konfliktvergleich, nicht aber die räumliche Prüfung.

## 10. Die auslösenden Objekte wiederfinden

```python
anchors = np.isin(
    geometry.ids,
    window.event.result.anchors
)
```

Die aktuellen Track-IDs werden mit den IDs verglichen, die das bestätigte
Ereignis ausgelöst haben. Beispiel:

```text
geometry.ids                = ["A", "B", "C"]
window.event.result.anchors  = ("B",)
anchors                     = [False, True, False]
```

Damit bleibt das auslösende Objekt bei gültiger Geometrie in der Auswahl.
Eine ankerlose Szenenregel liefert hier keine passenden Objekt-IDs.

## 11. Die endgültige Relevanzmaske berechnen

```python
relevant = geometry.valid & (
    sector
    | nearby
    | geometry.corridor_overlap
    | spatial
    | anchors
)
```

Ein Objekt wird ausgewählt, wenn:

- seine Geometrie gültig ist **UND**
- mindestens eine der fünf Bedingungen erfüllt ist.

`|` bedeutet elementweises ODER. Die Bedingungen werden nicht gewichtet und
müssen nicht gemeinsam erfüllt sein.

| Maske | Aussage |
|---|---|
| `sector` | Objektzentrum liegt im Einflusssektor. |
| `nearby` | Fahrzeug liegt innerhalb des Manöverumkreises. |
| `geometry.corridor_overlap` | Objektfläche überschneidet den Ego-Referenzkorridor. |
| `spatial` | Eine Prognose verläuft räumlich nahe am Korridor. |
| `anchors` | Objekt hat das bestätigte Ereignis ausgelöst. |
| `geometry.valid` | Die geometrischen und für die Prüfung benötigten numerischen Daten sind nutzbar. |

Damit reicht beispielsweise:

```text
gültige Geometrie + Fahrzeug innerhalb von 30 m
→ relevant
```

**`conflicts` ist keine zusätzliche Voraussetzung dieser Auswahl.**
Die Methode erfasst dadurch einen breiten Entscheidungskontext. Sie berechnet
noch keine gesonderte Kritikalitätsstufe, die aus allen Kandidaten nur die für
ein konkretes Manöver entscheidenden Objekte auswählt.

Eine Korridorüberschneidung beweist außerdem nicht, dass das Objekt die Ursache
eines Ego-Stillstands ist. Ein aufgezeichneter Plan kann beispielsweise bereits
vor dem Hindernis enden oder ausweichen.

## 12. Die Auswahlgründe dokumentieren

```python
reasons = build_reasons(
    geometry, sector, nearby, spatial, anchors, conflicts
)
```

Diese Funktion übersetzt die Prüfergebnisse in lesbare Bezeichnungen, etwa:

```python
(
    "inside_influence_sector",
    "occupies_reference_corridor",
    "trigger_anchor",
)
```

Mögliche Bezeichnungen sind:

| Bezeichnung | Erklärung |
|---|---|
| `inside_influence_sector` | Innerhalb des Einflusssektors. |
| `nearby_maneuver_context` | Fahrzeug im Manöverumkreis. |
| `occupies_reference_corridor` | Überschneidung mit dem Referenzkorridor. |
| `predicted_path_near_corridor` | Prognose nahe am Korridor. |
| `possible_timed_conflict` | Möglicher zeitgleicher Prognosekonflikt. |
| `trigger_anchor` | Auslösendes Objekt. |
| `invalid_geometry` | Geometrie der Objektzeile nicht gültig. |

Die Gründe erscheinen später im JSON und im Hovertext des Plots.
`build_reasons()` verändert die Auswahl nicht und berechnet keine zusätzliche
Kritikalitätsbewertung. Die Gründe dokumentieren die jeweiligen Prüfergebnisse;
die Gültigkeitsmaske bleibt für die tatsächliche Auswahl maßgeblich.

## 13. Das gemeinsame Ergebnis zurückgeben

```python
return AnalysisResult(
    context,
    relevant,
    ~geometry.valid,
    reasons,
    conflicts,
    traffic,
    map_context,
    zone,
)
```

| Feld | Inhalt |
|---|---|
| `context` | Gemeinsamer Zustand, Historie und Geometrie. |
| `relevant` | Auswahlmaske für gültige relevante Objekte. |
| `uncertain` | Unsicherheitsmaske; hier durch `~geometry.valid` gebildet. |
| `reasons` | Begründungen pro Objekt. |
| `predicted_conflict` | Mögliche zeitgleiche Konflikte als `True` oder `None`. |
| `traffic` | Ampel- und Kreuzungskontext. |
| `map_context` | Kartenbezogene Informationen. |
| `zone` | Punkte der darzustellenden Einflusszone. |

`~` kehrt eine boolesche NumPy-Maske elementweise um. Ein ungültiges Objekt
bekommt deshalb im normalen Analysepfad `uncertain=True`.

## 14. Wie JSON und Plot das Ergebnis verwenden

Der [SummaryBuilder](../output/summary.py) und der
[ScenePlotter](../output/plots.py) verwenden für den gefilterten Output:

```python
analysis.relevant
```

Unsichere Beobachtungen bleiben im Analyseergebnis erhalten, gehören aber nicht
zur gefilterten Objektliste für Prompts. Der SampleBuilder dokumentiert ihre
Anzahl als `excluded_uncertain_count` in der Auswahlqualität. Eine leere
Objektliste darf deshalb nicht als Beweis einer freien Straße gelten.
Der Gesamtplot verwendet weiterhin den vollständigen darstellbaren Kontext.

```mermaid
flowchart TD
    State[Endzustand des Beobachtungsfensters] --> Context[build_context]
    History[Bewegungshistorie] --> Context
    State --> Map[Kartenkontext]
    State --> Traffic[Ampel- und Kreuzungskontext]
    Map --> Traffic
    Context --> Geometry{Geometrie vorhanden?}
    Geometry -->|Nein| Unknown[unknown_analysis]
    Geometry -->|Ja| Masks[Sektor, Nähe, Korridor, Prognosen, Anker]
    Masks --> Selection[Gültig UND mindestens eine Bedingung]
    Masks --> Reasons[Gründe dokumentieren]
    Selection --> Result[AnalysisResult]
    Reasons --> Result
    Traffic --> Result
    Map --> Result
    Zone[Einflusszone als Polygon] --> Result
    Unknown --> Result
    Result --> JSON[JSON: ausschließlich relevante Objekte]
    Result --> RelevantPlot[Relevanzplot: ausgewählte darstellbare Objekte]
    Result --> AllPlot[Gesamtplot: alle darstellbaren aktuellen Objekte]
```

## 15. Warum viele Objekte ausgewählt werden können

Die fünf Auswahlbedingungen sind Alternativen. Der Einflusssektor ist deshalb
kein abschließender Filter: Ein Objekt außerhalb kann über `nearby`, den
Korridor, eine Prognose oder seine Rolle als Anker erhalten bleiben.

Auch Trigger- und Analyseparameter sind getrennt. Ein enger Triggersektor
begrenzt nicht automatisch den späteren Analysebereich.

Beispiel mit drei gültigen Objekten:

| Objekt | Im Sektor | Fahrzeug innerhalb 30 m | Korridorüberschneidung | Ergebnis |
|---|---|---|---|---|
| Auto direkt vor Ego | Ja | Ja | Ja | Relevant |
| Auto 20 m hinter Ego | Nein | Ja | Nein | Relevant |
| Fahrrad 35 m voraus im Sektor | Ja | Nein | Nein | Relevant |

Bei diesen Objekten ist keine zeitliche Konfliktbestätigung nötig, um in der
Auswahl zu bleiben. Für einen Output ausschließlich mit konkret kritischen
Objekten müsste nach dieser Kandidatenauswahl eine zusätzliche fachliche
Bewertung erfolgen. Die vorliegende Dokumentation beschreibt den aktuellen
Code und ändert die Auswahlregeln nicht.
