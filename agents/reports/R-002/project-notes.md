# R-002: lokaler Projektbefund zur Promptkompression

Datum: 13. November 2026. Autor: Hauptagent. Modus: `research`.
Untersuchter HEAD: `54c81061b569190233eba1fd9b66ee2bd8e1dfdf`, mit bestehenden
uncommitteten Änderungen. Diese Notiz dokumentiert Codeinspektion und lokale
Zeichenmessung; sie ist kein Modellbenchmark. Der
[Recherchebericht](research-report.md) enthält Quellen und Entwurf.

## Was heute tatsächlich passiert

- [compact_facts.py](../../../src/llm_pipeline/prompting/templates/compact_facts.py)
  ordnet die Daten in Abschnitte. Die gemeinsame Funktion `describe_fields()` in
  [formatting.py](../../../src/llm_pipeline/prompting/formatting.py) schreibt
  jeden Feldwert über `json.dumps()`. Verschachtelte Positions-, Beobachtungs-
  und Relevanzdaten bleiben deshalb JSON-Objekte beziehungsweise Arrays im Text.
- `output_instructions()` hängt das vollständige, eingerückte JSON Schema an.
  Das spätere Antwortobjekt darf trotzdem flach sein: Ein verschachteltes
  Eingabeschema ist keine Voraussetzung für eine strukturierte Antwort.
- Alle vier Standardtemplates kombinieren Szenendaten mit dem vollständigen
  [Systemtext](../../../experiments/system_prompts/semantic_advisor_v1.md) und den
  Definitionen aus dem [Aktionsset](../../../experiments/actions/semantic_maneuvers_v1.yaml).
  Nur den Szenenblock umzuformatieren beseitigt diese festen Kosten nicht.
- [maneuver_alternatives.py](../../../src/llm_pipeline/prompting/templates/maneuver_alternatives.py)
  enthält zusätzlich zur Anordnung nach Alternativen noch die komplette
  Faktendarstellung. Das erhöht die Wiederholung.
- [builder.py](../../../src/llm_pipeline/prompting/builder.py) setzt die
  tatsächliche Bildbeigabe, übergibt Kopien, prüft Eingabemutation und nichtleeren
  Text und sichert Quelltexte sowie Hashes. Diese Infrastruktur lässt sich bei
  einem späteren flachen Format beibehalten.
- [build_sample_data()](../../../src/scene_pipeline/output/data.py) begrenzt
  die Objektmenge bereits auf relevante Objekte. Ein Template darf diese
  Relevanz nicht erneut bestimmen oder Objekte zur Längeneinhaltung still kürzen.

## Nachgemessene Zeichenlängen eines gespeicherten Samples

Ausgangspunkt:
`samples/countscen1/countscen1.2/20261108T174647_168027Z/sample_02880123aa532b4e/llm_runs/20261108T174705_360936Z_3248ed2d/prompts/`.
Das Sample enthält vier ausgewählte Objekte. Es ist ein historisches Beispiel,
kein repräsentativer Durchschnitt über den Korpus.

| Variante | Gesamtzeichen | Suffix aus Ausgabeanweisung und JSON Schema | Suffixanteil |
|---|---:|---:|---:|
| compact_facts | 13.890 | 2.944 | 21,2 % |
| full_json | 15.518 | 2.944 | 19,0 % |
| maneuver_alternatives | 14.804 | 2.944 | 19,9 % |
| staged_assessment | 15.918 | 2.944 | 18,5 % |

Der aktuelle Systemtext hat 4.618 Zeichen. Für alle vier gespeicherten Texte
wurde geprüft, dass sie exakt mit diesem Text beginnen. Systemtext plus
Schemasuffix ergeben somit 7.562 Zeichen, etwa 54,4 % des `compact_facts`-Prompts;
die Aktionsdefinitionen sind darin noch nicht enthalten.

**Ableitung:** Ein kurzes Lückentextformat allein reicht für starke
Gesamtkompression nicht aus. Eine spätere Variante benötigt zusätzlich
kompakte Instruktionen und eine kürzere Darstellung des Antwortvertrags.
Das validierte Antwortschema kann dabei zunächst unverändert bleiben.
Ob ein kurzer Vertrag ohne ausgeschriebenes Schema hinreichend zuverlässig
ist, muss auf dem Zielmodell gemessen werden. Formatvorgabe im Prompt und
technisch erzwungene strukturierte Ausgabe sind verschiedene Dinge.

Reproduzierbare Messung, nur mit Python-Standardbibliothek:

```python
from pathlib import Path

system = Path('experiments/system_prompts/semantic_advisor_v1.md').read_text()
print('system_characters', len(system))
for path in sorted(Path('samples/countscen1/countscen1.2').rglob('prompt.txt')):
    text = path.read_text()
    start = text.index('Return only valid JSON matching this schema:')
    suffix = len(text) - start
    print(path.parent.name, len(text), text.startswith(system), suffix,
          round(100 * suffix / len(text), 1))
```

Zeichen sind keine Tokens. Es wurden keine Tokenisierung, Inferenz,
Latenzmessung oder Qualitätsbewertung durchgeführt. Ein erster zusätzlicher
Messversuch mit PyYAML scheiterte an `ModuleNotFoundError: yaml` im verwendeten
System-Python; es wurde nichts installiert. Die oben dokumentierte Messung
lief anschließend erfolgreich ohne Zusatzpakete.

## Feldabbildung für ein späteres flaches Format

Grundlage: [SampleData](../../../src/scene_pipeline/types.py),
[Szenenschema](../../../src/scene_pipeline/output/scene.schema.json) und die
[fachlichen Regeln](../../../experiments/system_prompts/semantic_advisor_v1.md).
Die konkreten Feldnamen im Entwurf sind Vorschläge, keine neue Schnittstelle.

| Flacher Block | Vorhandene Quelle | Beim Kürzen erhalten |
|---|---|---|
| EGO | `scene.ego` | Geschwindigkeit mit Einheit, Gang; Stillstand nicht aus Wartezeit allein ableiten. |
| WAIT | `scene.ego_waiting` | Dauer, Untergrenzenkennzeichen, zugeordnete IDs und nicht etablierte Kausalität. Der heutige Name `blocking_object_id` begründet keine Stopursache. |
| ROUTE | `scene.route` | Richtung und berichtete Spuralternative; unbekannt nicht als geradeaus darstellen. |
| LEFT LANE | `scene.left_lane` | Fahrtrichtung, Legalität, Freiraum bis Stopplinie, Rückraum und Konflikt getrennt. Kein pauschales `safe=true`. |
| SIGNAL | `scene.traffic_signal` | Beobachteter Zustand und Ego-Zuordnung getrennt von Plannerreferenz und Stopplinienabstand. |
| SIGNAL OBSERVATION / SIGNAL ELEMENT | `traffic_signal.observations` | Bei Aufnahme flache wiederholbare Blöcke mit Elternreferenz statt eingebettetem JSON. Rohcodes benötigen eine dokumentierte Bedeutung; das Template darf keine ungesicherte Ego-Zuordnung ergänzen. |
| INTERSECTION | `scene.intersection` | Vorhandensein, Entfernung und verfügbare Plannergeometrie getrennt. |
| OBJECT | `scene.objects` | Unveränderte ID, Klasse, Position, Bewegung, Stillstandsdauer samt Untergrenze, Korridorüberlappung, Konflikt und Aktivitätsevidenz. |
| OBJECT CUE / OBJECT SELECTION REASON | Objektattribute | Bei Mehrfachwerten wiederholbare Zeilen mit Objekt-ID; keine Stopursache aus Selektionsgründen ableiten. |
| CONTEXT | `scene.analysis` | Korridorquelle, Prognosehorizont und Definitionen, insbesondere Distanzreferenz. |
| IMAGE | `camera` und tatsächliche Variante im Builder | Beigabe, Verfügbarkeit und Alter; Bild ohne verifizierte Projektion nicht Objekt-IDs zuordnen. |
| QUALITY | `quality` | Vorselektion und ausgeschlossene unsichere Geometrie sichtbar lassen; leere Auswahl beweist keine freie Straße. |

Nicht jedes Feld muss in jeder späteren Minimalvariante stehen. Die erste
Formatvergleichsvariante sollte jedoch denselben Faktenumfang behalten.
Feldentfernung und Zahlenrundung sind separate Eingriffe mit eigenem
Informationsverlust. Dazu gehören vor allem Rohbeobachtungen, Metadaten und
Relevanzgründe; ihre Entfernung darf nicht unbemerkt als bloße Formatänderung gelten.

## Prüfrahmen für den Rechercheentwurf

- Ein Block pro Sachverhalt; wiederholbare Blöcke referenzieren ihre Objekt-
  oder Beobachtungs-ID. Keine JSON-Objekte innerhalb von Platzhaltern verstecken.
- Feste Reihenfolge und selbsterklärende Namen bevorzugen. Keine unbeschrifteten
  Zahlenkolonnen, Binärcodes oder ständig wechselnde Abkürzungen.
- `unknown`, `true` und `false` als drei getrennte Zustände behandeln.
  `not_established` und eine nicht beobachtete Aktivität sind weitere ausdrücklich
  zu beschreibende Semantiken und kein negatives Messergebnis.
- Fehlende Werte, Untergrenzen, Bildalter und Prognosehorizont nicht zu einer
  einzigen unspezifischen Unsicherheitsangabe zusammenfassen.
- Das Schema zunächst extern unverändert validieren. Eine Empfehlung für einen
  kleineren Ausgabeumfang ist eine eigene Vertragsänderung und bleibt Vorschlag.
- Noch kein universelles Tokenbudget oder bevorzugtes zukünftiges kleines
  Modell festlegen: Der Auftrag nennt dafür keine konkrete Modellkennung.
