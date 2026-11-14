# R-002 — Kompakte Promptvorlagen aus flachen, wiederholbaren Textblöcken

**Auftrag:** Zuerst Quellen für den Aufbau einer stark komprimierten Promptvorlage für ein kleines lokales LLM/VLM recherchieren und die Ergebnisse in einem Report zusammenstellen. Gewünscht ist ein gut lesbarer Lückentext aus wiederholbaren Blöcken ohne verschachtelte Eingabestruktur.

**Datum / Autor:** 13. November 2026 / Recherche-Agent, integriert durch den Hauptagenten. **Modus:** `research`; keine Implementierung und keine Modellaufrufe. **Untersuchter Stand:** Git-HEAD `54c81061b569190233eba1fd9b66ee2bd8e1dfdf` mit vorhandenem, fremdem uncommittetem Arbeitsstand. Dieser wurde nicht verändert. Der gezielte Anschluss an die vorhandene [Literaturrecherche](../../../research/README.md) wurde vor der Webrecherche gelesen.

## 1. Empfehlung vorweg

Für dieses Projekt empfiehlt sich als nächste Versuchsvariante ein **deterministischer Lückentext mit kurzen, beschrifteten Satzblöcken**:

1. Eine knappe feste Aufgabe und die unverzichtbaren Evidenzregeln.
2. Je ein flacher Block für Ego, Route, Spurangebot, Verkehrssteuerung und Messkontext.
3. Derselbe kurze `OBJECT`-Block für jedes bereits ausgewählte relevante Objekt.
4. Ein expliziter, begrenzter Aktionsraum und ein separat betrachteter Antwortvertrag.

Die engsten Aufbauvorbilder sind **Driving with LLMs** für die regelbasierte Verbalisation numerischer Objektzustände und **DiLu** für standardisierte Szenensätze und feste Platzhalter. **FastDrive** ist eine wichtige Analogie für knappe Attribute und kleine spezialisierte Modelle, aber keine direkt übernehmbare Zero-shot-Promptlösung. [Driving with LLMs, §3.2](https://arxiv.org/html/2310.01957v2#S3.SS2), [DiLu, §3.3 und Appendix A.2](https://proceedings.iclr.cc/paper_files/paper/2024/file/93c936b9e492def9c00782cab79dbc6d-Paper-Conference.pdf), [FastDrive, §III–V](https://arxiv.org/html/2506.05442v1).

**Die Forschung belegt keinen allgemeinen Sieger „Flachtext schlägt JSON“.** Sie begründet, mehrere klar definierte Formate am eigenen Modell zu vergleichen. „Flach, kurz und wiederholbar“ ist hier zunächst die gewünschte und plausible Gestaltungshypothese. Eine feste optimale Tokenzahl oder eine lokale Latenzverbesserung ist noch nicht gemessen. [FormatSpread](https://proceedings.iclr.cc/paper_files/paper/2024/file/6c0e99d736da621403018ca7b32b1a4d-Paper-Conference.pdf), [He et al.](https://arxiv.org/html/2411.10541v1).

## 2. Tatsächlich gelesene Primärquellen

Alle folgenden Quellen wurden am **13.11.2026** geöffnet. „Gelesen“ bezeichnet die angegebenen Abschnitte, keine behauptete vollständige Literaturauswertung. Angaben zu fremder Hardware sind keine Prognose für den M4 oder die A6000.

| ID | Quelle, Herkunft, Jahr/Version | Typ und gelesener Umfang | Bedeutung für die Vorlage |
|---|---|---|---|
| Q1 | Long Chen, Oleg Sinavski, Jan Hünermann et al., Wayve: [Driving with LLMs: Fusing Object-Level Vector Modality for Explainable Autonomous Driving](https://arxiv.org/html/2310.01957v2), 2023, arXiv v2 vom 13.10.2023 ([Versionsnachweis](https://arxiv.org/abs/2310.01957v2)); [Originalcode `make_observation_prompt`](https://github.com/wayveai/Driving-with-LLMs/blob/main/utils/prompt_utils.py) | Paper/Autorenrepository; §3.1–3.4, §4.1, Grenzen; Generatorcode für Fahrzeuge, Fußgänger, Ego und Route | Direktes Vorbild für deterministische Objektzeilen mit benannten Attributen und Einheiten. |
| Q2 | Licheng Wen, Daocheng Fu, Xin Li et al., Shanghai AI Laboratory/ECNU/CUHK: [DiLu: A Knowledge-Driven Approach to Autonomous Driving with Large Language Models](https://proceedings.iclr.cc/paper_files/paper/2024/file/93c936b9e492def9c00782cab79dbc6d-Paper-Conference.pdf), ICLR 2024; [Code](https://github.com/PJLab-ADG/DiLu) | Konferenzpaper/Repository; §3.3, §4.1, Appendix A.2/Fig. 7–8, README | Feste Satzstruktur, Szenenplatzhalter und einzelne Fahrzeugbeschreibungen; Komponenten des Gesamtansatzes getrennt betrachten. |
| Q3 | Hao Jiang, Chuan Hu, Yukang Shi, Yuan He, Ke Wang, Xi Zhang, Zhipeng Zhang: [Structured Labeling Enables Faster Vision-Language Models for End-to-End Autonomous Driving](https://arxiv.org/html/2506.05442v1), 2025, arXiv v1, FastDrive | Preprint; §III–V, Tab. I/IV, Modell- und Trainingsbeschreibung | Knapp definierte Attribute und diskrete Entscheidungen; kleines trainiertes VLM. |
| Q4 | Melanie Sclar, Yejin Choi, Yulia Tsvetkov, Alane Suhr, UW/AI2/Berkeley: [Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design](https://proceedings.iclr.cc/paper_files/paper/2024/file/6c0e99d736da621403018ca7b32b1a4d-Paper-Conference.pdf), ICLR 2024; [FormatSpread-Code](https://github.com/msclar/formatspread) | Konferenzpaper; §2–4.2 und Fig. 1/3/4 | Gleiche Bedeutung garantiert bei geändertem Separator oder Label keine gleiche Modellantwort. |
| Q5 | Jia He, Mukund Rungta, David Koleczek, Arshdeep Sekhon, Franklin X Wang, Sadid Hasan, Microsoft/MIT: [Does Prompt Formatting Have Any Impact on LLM Performance?](https://arxiv.org/html/2411.10541v1), 2024, arXiv v1 | Preprint; §2–5, Schlussfolgerungen/Grenzen | Kontrollierter Vergleich von Text, Markdown, JSON und YAML bei gleichbleibendem Inhalt. |
| Q6 | Nikita Neveditsin, Pawan Lingras, Vijay Mago, Saint Mary's/York: [Evaluating Structured Output Robustness of Small Language Models for Open Attribute-Value Extraction from Clinical Notes](https://arxiv.org/html/2507.01810v1), 2025, arXiv v1 | Preprint; §3–4, Eingang Fehleranalyse; kein medizinischer Anwendungstransfer | Gegenbeleg zur Annahme, ein flacher Input verlange ebenfalls YAML oder freien Text als Output. |
| Q7 | Hugging Face: [A smol course — Chat Templates](https://huggingface.co/learn/smol-course/unit1/2), fortlaufende offizielle Dokumentation, abgerufen 2026 | Hersteller-/Bibliotheksdokumentation; Base/Instruct, Rollen, Anwendung und Debugging von Chat-Templates | Szenentext und technisches Chat-Template sind verschiedene Ebenen. |

### 2.1 Kernarbeiten: Methode, Daten, Evaluation und Grenzen

**Q1 — Driving with LLMs.** Objektvektoren werden mit `lanGen` in kurze Beobachtungssätze überführt; der echte Generator baut pro Fahrzeug beziehungsweise Fußgänger eine beschriftete Zeile. Das Gesamtsystem trainiert Vektorencoder/V-former und LoRA an LLaMA-7B. Daten: eigene 2D-Simulation, 10.000 QA-Szenen mit etwa 160.000 QA-Paaren; separate 1.000 Evaluationsszenen. Input sind im Modell gelernte Vektorrepräsentationen plus Fragen, Output Fahr-QA und numerische Aktionen; Bewertung unter anderem Wahrnehmungs- und Aktionsfehler. Code und Modellzugang werden angeboten; Gewichte wurden nicht heruntergeladen. Hardware wurde in den gelesenen Abschnitten nicht eindeutig festgestellt. **Übertragbar ist der Generatoraufbau; die Ergebnisse belegen keine entsprechende Leistung eines unverändert geprompteten lokalen Modells.** [Paper](https://arxiv.org/html/2310.01957v2), [Generator](https://github.com/wayveai/Driving-with-LLMs/blob/main/utils/prompt_utils.py).

**Q2 — DiLu.** Ein Szenendeskriptor erzeugt standardisierte natürliche Sätze zu Straße, Ego und umgebenden Fahrzeugen. Das Prompt enthält feste Instruktionen sowie Platzhalter für Szene, Fahrabsicht und verfügbare Aktionen. Das Gesamtsystem ergänzt abgerufene Beispiele, ausführliche Reasoning-Ausgaben, Reflexion und Memory. Evaluation erfolgt in Highway-env; §4.1 vergleicht verschiedene Memory-/Few-shot-Einstellungen über zehn Seeds. Die Paper-Konfiguration nutzt Cloudmodelle für Reasoning/Reflexion; deren Serving-Hardware ist unbekannt. Code ist öffentlich; eigene lokale Gewichte sind für diesen API-Ansatz nicht der zentrale Liefergegenstand. **Der Deskriptor passt zur Lückentext-Idee; die lange Reasoning-/Memory-Schleife passt nicht zum angestrebten Minimalprompt.** [Konferenzpaper](https://proceedings.iclr.cc/paper_files/paper/2024/file/93c936b9e492def9c00782cab79dbc6d-Paper-Conference.pdf).

**Q3 — FastDrive.** NuScenes-S vereinheitlicht Szenen-, Objekt- und Entscheidungsattribute. FastDrive kombiniert einen Visionencoder mit einer Qwen2.5-0.5B-Sprachkomponente zu etwa 0,9B Gesamtparametern und reduziert optional visuelle Tokens. Output enthält strukturierte Szenen-/Objektinformationen und diskrete laterale/longitudinale Entscheidungen. Laut §V werden ungefähr 84.000 Trainings- und 18.000 Test-QAs verwendet; Experimente erfolgen auf acht RTX 4090. Evaluiert werden unter anderem Sprachmetriken, Wahrnehmung, Entscheidungsgenauigkeit und FPS. Ein nutzbares Code-/Gewichtepaket wurde in dieser Recherche nicht verifiziert. **Kompakte Labels, Architektur, Training und Bildtokenreduktion wirken zusammen; die berichtete Beschleunigung lässt sich nicht dem Promptkürzen allein zuschreiben. Das Paperformat ist teilweise verschachtelt.** [Preprint](https://arxiv.org/html/2506.05442v1).

**Q4 — FormatSpread.** Die Studie verändert bedeutungserhaltend Labels, Separatoren, Großschreibung und Zwischenräume. Untersucht werden unter anderem LLaMA-2-7B/13B/70B und Falcon-7B/Instruct auf 53 Super-NaturalInstructions-Aufgaben mit ein beziehungsweise fünf Beispielen. Input sind formatierte Klassifikations-/Multiple-Choice-Aufgaben, Output Labels; bewertet werden unter anderem Optionsranking und Antwortpräfixe. Formatwahl erzeugt erhebliche Leistungsunterschiede, die zwischen Modellen nicht zuverlässig übertragbar sind. Code ist verfügbar; Gewichte kommen von den untersuchten Modellfamilien. Hardware ist für den hier gelesenen Befund nicht eindeutig erfasst. **Das rechtfertigt einen kleinen kontrollierten Formatvergleich, keine Überlegenheit eines bestimmten Blocklayouts in Fahrszenen.** [Konferenzpaper](https://proceedings.iclr.cc/paper_files/paper/2024/file/6c0e99d736da621403018ca7b32b1a4d-Paper-Conference.pdf).

**Q5 — Formatvergleich von He et al.** Gleiche Platzhalterinhalte werden in Text, Markdown, JSON und YAML serialisiert. Tests betreffen Sprachaufgaben, Codegenerierung und Codeübersetzung mit GPT-3.5-/GPT-4-APIvarianten. Bewertung umfasst Aufgabenerfolg, Antwortkonsistenz und Übertragbarkeit bevorzugter Formate. Es existiert kein universell optimales Format. Anbieterhardware und Modellgewichte sind nicht zugänglich; ein eigenständiger Code-Release wurde hier nicht verifiziert. **Methodisch passend für die Trennung von Format und Inhalt; kein lokaler Small-Model-Fahrbenchmark.** [Preprint](https://arxiv.org/html/2411.10541v1).

**Q6 — Strukturierter Output kleiner Modelle.** Sieben offene Instructionmodelle mit 3–14B Parametern extrahieren Informationen aus EHRCon/MIMIC-III-Notizen in JSON, YAML oder XML. Die Studie vergleicht offene und gezielte Aufgaben und misst Parsebarkeit, ausdrücklich keine Inhaltsrichtigkeit. JSON ist in diesem Setup robuster; gezieltere Aufgaben helfen. Die Studie nennt 105 Notizen, weist jedoch abweichende Summen in ihrer Notiztyp-Tabelle auf; diese kleine Inkonsistenz wird nicht als eigene Datenbasis übernommen. Hardware und projektspezifischer Code-Release wurden in den gelesenen Teilen nicht verifiziert. **Ein Grund, Inputformat und Outputformat unabhängig zu entscheiden; kein Beleg für Fahrqualität.** [Preprint](https://arxiv.org/html/2507.01810v1).

**Q7 — Chat-Templates.** Die Dokumentation erklärt Rollen, modellabhängige Spezialtokens und das Anwenden des vorgesehenen Chat-Templates. Es handelt sich um eine technische Referenz ohne eigenen Fahrdatensatz, Leistungsvergleich oder Hardwaremessung. **Eine Überschrift `SYSTEM` im Lückentext ersetzt keine Systemrolle; der neue Szenentext soll in den vom Modell erwarteten Chatrahmen eingebettet werden.** [Offizielle Dokumentation](https://huggingface.co/learn/smol-course/unit1/2).

## 3. Befund, eigene Ableitung und Projektbezug

### 3.1 Was am bestehenden Aufbau komprimiert werden kann

Der tatsächliche [Formatter](../../../src/llm_pipeline/prompting/formatting.py) erzeugt derzeit Zeilen pro Feld, serialisiert darin enthaltene Dictionaries und Listen aber wieder als JSON. `compact_facts_v1` ist dadurch noch kein durchgängig flacher Lückentext. Zusätzlich werden unveränderter Systemtext, Aktionsdefinitionen und das vollständige eingerückte Antwortschema angehängt. `maneuver_alternatives_v1` wiederholt alternativebezogene Fakten anschließend im vollständigen Szenenteil. Die [Templatearchitektur](../../../src/llm_pipeline/ARCHITEKTUR.md#6-python-templates) erlaubt eine neue Darstellungsform, untersagt aber neue Relevanzentscheidungen oder fachliche Berechnungen im Template.

Konkrete Feldabbildung, Codepfade und Prüfbefehle stehen in den [Projektnotizen des Hauptagenten](project-notes.md). Die dort dokumentierte Nachmessung eines gespeicherten `countscen1.2`-Samples mit vier Objekten ergibt 13.890 Zeichen für `compact_facts_v1`. Systemtext (4.618) plus Ausgabeanweisung und Schema (2.944) belegen zusammen bereits 7.562 Zeichen beziehungsweise 54,4 % dieses Prompts; Aktionsdefinitionen kommen noch hinzu. Das sind **Zeichen in einem konkreten gespeicherten Fall**, keine Tokenzahlen und keine Laufzeitmessung. Das verdeutlicht lediglich, warum der feste Anteil neben den Objektblöcken untersucht werden sollte. [Nachweis und Grenzen](project-notes.md).

**Eigene Ableitung:** Der größte sinnvolle erste Schritt ist ein expliziter Renderer für bekannte Felder mit kurzen Sätzen. Nur Überschriften oder äußere JSON-Klammern zu entfernen, beseitigt die innere Verschachtelung und den gemeinsamen Instruktionsanteil nicht.

### 3.2 Konkrete Bauprinzipien als Gestaltungsvorschlag

Die folgende Liste ist die **eigene Übertragung** auf dieses Repository; die Quellen liefern Vorbilder und Prüfmethoden, keinen fertig validierten Prompt.

| Gestaltung | Konkrete Regel | Zu prüfen |
|---|---|---|
| Feste Satzschablone | Ein Begriff und dieselbe Reihenfolge je Block: `OBJECT {id}: {class}. Forward {x} m; left {y} m.` | Versteht das kleine Modell die Zuordnung auch bei vielen Objekten? |
| Flache Wiederholung | Ein Objekt nach dem anderen auf derselben Ebene; keine JSON-Unterobjekte, keine eingerückten Bäume | Zahl, IDs und Felder bleiben vollständig zugeordnet. |
| Beschriftete Werte | Kurze verständliche Labels statt Positionscodes wie `O1 C 12 2 0 T` | Ersparnis gegen Verwechslungsfehler abwägen. |
| Einheiten und Bezug | Meter, Sekunden und m/s sichtbar; Bezug und Vorzeichen einmal definieren | Keine Verwechslung von Abstand, Stoßfängerfreiraum und Längsposition. |
| Explizites Unbekannt | Für jede vorgesehene Lücke `unknown`, wenn ihr Wert fehlt; `true`/`false` bleiben getrennt | Fehlender Wert wird nicht zu Freigabe. |
| Stabile Begriffe | `corridor overlap` bleibt Überlappung; nicht zu `blocking car` umformulieren | Keine neue Kausalität durch Verkürzung. |
| Instruktionen einmal | Zentrale Regeln einmal voranstellen; Fakten nicht bei jedem Manöver erneut abdrucken | Regeln werden noch zuverlässig beachtet. |
| Wiederholbare Zusatzbelege | Mehrere Ampelbeobachtungen oder Aktivitätshinweise als einzelne flache `SIGNAL_OBSERVATION`-/`CUE`-Zeilen | Keine versteckte Zusammenfassung oder Auswahl. |
| Kontrollierte Kürzung | Erst Darstellung verkürzen; Feldentfernung, Rundung und Codewechsel separat testen | Einsparung darf keinen ungesehenen Informationsverlust verdecken. |

Ausgangspunkt sind die beobachteten Satzgeneratoren von [Q1](https://github.com/wayveai/Driving-with-LLMs/blob/main/utils/prompt_utils.py) und [Q2](https://proceedings.iclr.cc/paper_files/paper/2024/file/93c936b9e492def9c00782cab79dbc6d-Paper-Conference.pdf). Die Stabilität der konkreten Schreibweise muss nach dem Prinzip aus [Q4](https://proceedings.iclr.cc/paper_files/paper/2024/file/6c0e99d736da621403018ca7b32b1a4d-Paper-Conference.pdf) geprüft werden.

## 4. Entwurf einer Lückentext-Vorlage

**Status: Designskizze, kein implementiertes oder gemessenes Template.** Englisch hält die vorhandenen Codes und Projektprompts konsistent; eine besondere Überlegenheit gegenüber Deutsch wurde hier nicht untersucht. Alle `{...}`-Lücken werden deterministisch aus vorhandenen Fakten gefüllt. Wiederholungsregeln stehen außerhalb des Modellprompts. Keine Lücke soll vom LLM erfunden werden.

### 4.1 Kurzer fester Regelblock

Der folgende Block ist ein Kandidat für eine spätere Instruktionskürzung, **keine nachgewiesen gleichwertige Ersetzung** des vorhandenen Systemprompts:

```text
TASK: Recommend one next maneuver for planner evaluation. Do not authorize execution.
RULES: unknown means unknown. Missing observations do not prove absence.
Use reported facts. Corridor overlap does not prove stopping cause.
Lane availability does not prove maneuver safety. Address known conflicts.
Compare traffic waiting with local obstruction. Do not bypass ordinary traffic waiting.
Consider reported legal, useful same-direction alternatives; list missing planner checks.
Immediate hazard takes priority. Use ABSTAIN if essential context is insufficient.
Use only supplied IDs. Image cues are scene-level; no verified image-to-ID mapping exists.
The front image does not prove rear clearance, exact motion or flashing lights.
Return only the requested JSON and a short evidence-based explanation.
```

Ausgelagerte Felddefinitionen und ein vollständiger Antwortvertrag sind weiterhin nötig. Insbesondere die detaillierten Regeln zu Ampelzuordnung, Datenfrische, gemeldetem sicheren Rückraum, Routennullwerten und Beobachtungsuntergrenzen dürfen nicht durch diesen beispielhaften Kurzblock verschwinden. Die späteren Regressionstests müssen deren Erhalt prüfen.

### 4.2 Flacher Szenenteil aus wiederholbaren Blöcken

```text
MEASUREMENTS: Coordinates are ego-relative; forward>0 ahead, left>0 left.
Distance is XY reference-point distance, not bumper clearance.
Corridor source {corridor_source}; prediction horizon {horizon_s} s; map available {map_available}.

EGO: Speed {ego_speed_mps} m/s; gear {ego_gear}.
WAITING: Observed duration {waiting_s} s; lower bound {waiting_lower_bound}.
Reported related object IDs {waiting_object_ids}; causal relationship {waiting_causal_relationship}.

ROUTE: Direction {route_direction}; lanes {total_lanes}; same-direction lanes {same_direction_lanes}.
LEFT LANE: Available {left_available}; same direction {left_same_direction}; legal {left_legal}.
Reported clear to stop line {left_clear_to_stop_line}; rear gap safe {rear_gap_safe}; predicted conflict {left_conflict}.

TRAFFIC SIGNAL: State {signal_state}; ego association {signal_association}.
Observed stop-line distance {stop_line_m} m; planner reference distance {planner_reference_m} m.
INTERSECTION: Present {intersection_present}; distance {intersection_distance_m} m; planner geometry available {intersection_planner_geometry_available}.

OBJECT {id}: Class {class}; forward {forward_m} m; left {left_m} m; distance {distance_m} m; lane {lane}.
Speed {speed_mps} m/s; longitudinal velocity {longitudinal_velocity_mps} m/s.
Observed stationary {stationary_s} s; lower bound {stationary_lower_bound}.
Corridor overlap {corridor_overlap}; predicted conflict {predicted_conflict}.
Activity cues {activity_cues}; selection status {selection_status}; selection reasons {selection_reasons}.

CAMERA: Attached {camera_attached}; status {camera_status}; age {camera_age_s} s.
QUALITY: Selection policy {selection_policy}; excluded uncertain {excluded_uncertain_count}; geometry available {geometry_available}.
```

`OBJECT` wird null- bis n-mal mit identischem Aufbau ausgegeben. Bei null Objekten lautet ein eigener Satz: `OBJECTS: None selected; this does not establish an empty road.` Mehrere Werte bleiben einfache beschriftete Aufzählungen auf derselben Ebene. Das ist flache Wiederholung, keine Rekursion. Die `INTERSECTION`-Lücken entsprechen den vorhandenen Feldern `present`, `distance_m` und `planner_geometry_available`; kein Dictionary wird als Inhalt einer Lücke eingesetzt.

Die Skizze zeigt mehr fachliche Felder, als ein späterer Minimalversuch möglicherweise benötigt. Sie ist ein Ausgangspunkt für einen nachvollziehbaren Feldvertrag. Sie enthält noch nicht jede verschachtelte Ampelbeobachtung, jedes Kontextfeld oder jede Detailregel. Deshalb darf man sie weder als verlustloses Rendern von `SampleData` noch als fertigen Minimalprompt ausgeben. Für den vollständigen ersten Formatversuch müssen alle nicht abgebildeten Fakten nach der [Feldtabelle](project-notes.md) ergänzt werden. Wiederholungen bleiben lesbare Sätze, beispielsweise:

```text
ACTIVITY for {object_id}: {supplied_activity_cue}.
RELEVANCE for {object_id}: {supplied_selection_reason}.
SIGNAL OBSERVATION {index}: Source ID {signal_id}; schema {signal_schema}; type {signal_type}.
SIGNAL ELEMENT for observation {index}: Color code {color}; shape code {shape}; status code {status}; confidence {confidence}.
```

Die Signalcodes bleiben uninterpretiert, solange keine geprüfte Übersetzung vorliegt; aus diesen Zeilen folgt keine Egoassoziation. Der Index bezeichnet nur die Beobachtungszeile und darf keine verifizierte Objekt-/Ampelassoziation vortäuschen. `ACTIVITY`-/`RELEVANCE`-Zeilen sind **alternative Darstellungen** zu den Listen in der `OBJECT`-Skizze: im tatsächlichen Prompt genau eine der beiden Formen verwenden. Bei leerer Liste wird die Leere explizit als Beobachtungsstatus genannt. Für frei gelieferte Texte ist ein Escaping-/Zeilenregelwerk nötig, damit ein Hinweis keine Blockgrenzen oder Instruktionen vortäuscht.

### 4.3 Konkretes synthetisches Beispiel für die Wiederholung

Die folgenden Werte sind **frei erfundene Demonstrationsdaten**, keine Projektmessung und keine annotierte Sollentscheidung:

```text
OBJECT O1: Class car; forward 14 m; left 0.2 m; distance 14.0 m; lane unknown.
Speed 0 m/s; longitudinal velocity 0 m/s.
Observed stationary 6 s; lower bound true.
Corridor overlap true; predicted conflict unknown.
Activity cues none observed; selection status relevant; selection reasons occupies_reference_corridor.

OBJECT O2: Class bicycle; forward 8 m; left 3 m; distance 8.5 m; lane unknown.
Speed 2 m/s; longitudinal velocity unknown.
Observed stationary unknown s; lower bound false.
Corridor overlap false; predicted conflict unknown.
Activity cues none observed; selection status relevant; selection reasons nearby_maneuver_context.
```

`none observed` darf ausschließlich die fehlenden gelieferten Hinweise ausdrücken und bedeutet nicht „keine Aktivität“. Für eine erste Implementierung wäre die noch eindeutigere Schreibweise `Activity cues: empty observation list` vorzuziehen. Bei O2 ist die Dauer unbekannt; `lower bound false` ist das boolesche Begleitfeld und liefert keinen Dauerwert. Das Beispiel enthält absichtlich keine Empfehlung, um keine Sollantwort in das Eingabeformat einzubauen.

### 4.4 Aktionen und Output separat komprimieren

Die bestehenden neun Empfehlungscodes und vier Interpretationen bleiben zunächst erhalten. Lange Aktionscodes können zur Robustheit beitragen; Kürzel wie `L`, `W` oder `A` benötigen zusätzliche Bedeutungserklärungen und eine neue Zuordnung. Das ist ein eigenständiger Versuch, keine kostenlose Textkürzung.

Der erste Formatversuch verwendet unveränderte Aktionen und dasselbe sieben Felder umfassende JSON-Antwortschema. Danach kann man unabhängig prüfen, ob ein **kurzer textueller Antwortvertrag bei unverändertem extern validiertem Schema** genügt:

```text
OUTPUT: One JSON object, all seven keys, no extra keys.
scene_interpretation: one allowed interpretation.
recommendation: one allowed maneuver.
supporting_object_ids: unique supplied IDs.
reason_codes, required_checks, evidence_conflicts: unique allowed codes.
explanation: one nonempty short evidence-based string, at most 600 characters.
```

Die erlaubten Interpretationen, Manöver und Codes müssen weiterhin eindeutig mitgeliefert oder durch tatsächlich unterstütztes constrained decoding festgelegt sein. Die Skizze allein ist **kein vollständiger Antwortvertrag**. Weniger Felder, neue Codes oder Zeilenausgabe ändern dagegen die Schnittstelle und die Bewertung; das wäre eine spätere, gesonderte Variante. Ein flacher Input kann weiterhin JSON ausgeben. [Q6](https://arxiv.org/html/2507.01810v1).

## 5. Fachliche Semantik, die beim Kürzen erhalten bleiben muss

Diese Anforderungen stammen aus dem aktuellen [Projektkontext](../../PROJECT_CONTEXT.md), [Systemprompt](../../../experiments/system_prompts/semantic_advisor_v1.md) und [Aktionsset](../../../experiments/actions/semantic_maneuvers_v1.yaml):

- `unknown` ist weder `false` noch „frei“; `0` ist ein bekannter Zahlenwert. Unbekannte Route bleibt unbekannt.
- Korridorüberlappung ist Geometrie. Die Auswahlbegründung eines Objekts ist keine Stopursache. Ein als `not_established` gespeicherter Kausalbezug darf nicht als „Ego wartet wegen O1“ erscheinen.
- Beobachtete Stillstands-/Wartezeiten können Untergrenzen sein. Sie sind weder Prognosehorizont noch Dauer einer nicht belegten kausalen Blockade.
- Abstand, vorwärts und links bleiben unterscheidbar. Geschwindigkeit oder ihr Längsvorzeichen beweisen keine Spurzugehörigkeit oder Fahrtrichtung.
- Gemeldete Spurverfügbarkeit, Legalität und Freiraum sind getrennte Angaben. Ein offener Ausführungscheck kann neben einem `CONSIDER_*` stehen; ein bekannter Konflikt darf nicht verschwinden.
- Ein bereits als sicher gemeldeter Rückraum soll anerkannt werden; erneute Prüfungen brauchen einen Grund wie Datenalter oder Widerspruch.
- Gemeldeter Ampelplanerbezug ist keine beobachtete Ampelfarbe und keine bestätigte Stopplinie. Fehlende Egoassoziation beweist keine Ampelabwesenheit.
- Bildanbindung und Bildalter müssen stimmen. Eine Frontaufnahme liefert keine Rückraumfreigabe und keine verifizierte Zuordnung sichtbarer Personen zu Objekt-IDs.
- Nur bereits ausgewählte Objekte und ihre vorhandenen IDs verwenden. Keine Ground Truth, Modellantwort oder neue Priorisierung in die Vorlage aufnehmen.

Diese Semantik macht einen Mindestumfang unvermeidbar. Die sinnvolle Optimierungsgröße ist **weniger Tokens bei erhaltener entscheidungsrelevanter Bedeutung**, nicht die kürzeste denkbare Zeichenfolge.

## 6. Realistische Optionen und Evaluationsplan

### 6.1 Drei getrennte Versuchsachsen

| Option | Relevanz / Neuheit | Aufwand und Voraussetzung | Versuch / Entscheidungskriterium |
|---|---|---|---|
| A: Gleiche Fakten, flache Satzblöcke | Höchste erste Priorität; Format selbst ist aus Q1/Q2 bekannt, keine Neuheitsbehauptung | Ein neuer Renderer und eine dokumentierte Feldabbildung; vorhandener Datenvertrag bleibt | Gegen vollständiges JSON und `compact_facts_v1` bei gleichen Instruktionen, Bildbedingungen und Outputvertrag. Akzeptieren bei geringerem Tokenbedarf und keinen neuen fachlichen Fehlern in Pflichtfällen. |
| B: Feste Instruktionen und Schemapräsentation kürzen | Wichtig, weil der feste Anteil auch nach A bleibt; Neuheit allenfalls durch konkrete systematische Evaluation | Erst semantischer Regelkatalog, dann knappe Formulierungen; externe Validierung bleibt | A gegen A plus kurzen Regeln beziehungsweise kurzen Antwortvertrag, jeweils eine Änderung. Bei stärkerer Unsicherheitsverwechslung oder ungültigen Codes zurücknehmen. |
| C: Fachliche Feldreduktion / Ausgabeänderung | Potenziell größte Einsparung, aber anderer Untersuchungsgegenstand | Erfordert separate Inhaltsablation und gegebenenfalls neuen versionierten Outputvertrag | Nur Felder entfernen, deren Beitrag auf Entwicklungsfällen geprüft wird; bei entscheidungsrelevanten Gegenbeispielen erhalten. Kein Training mit den ungefähr 35 Fällen planen. |

### 6.2 Kleiner, kontrollierter Ablauf als Vorschlag

1. **Vor Modellläufen:** Für jedes Feld festhalten, ob es gleichwertig dargestellt, weggelassen oder verändert wird. Getrennte Rechnungen für festen Regel-/Aktions-/Schemaanteil und variable Szenen-/Objektanteile. Zeichen und echte modellabhängige Tokens auseinanderhalten; keine neue Abhängigkeit oder Modelldownload allein dafür starten.
2. **Entwicklungsfälle:** Wenige vorhandene Ereignisse mit typischen Zuständen auswählen. Keine Szene gleichzeitig als Formatoptimierungsbeispiel und unabhängigen abschließenden Test behandeln. Zusammengehörige Replay-Zeitpunkte bleiben derselben Ereignisgruppe zugeordnet.
3. **Erste Vergleichsrunde:** Ein festgelegtes kleines Modell; drei Darstellungen desselben Inhalts, identische Bildverwendung und identischer Antwortvertrag. Bestehende Instructionvorlage als Referenz behalten. Quantisierung, Checkpoint, Chat-Template, Backend und Decoding dokumentieren. Kein günstiger Promptfall pro Modell nachträglich auswählen.
4. **Pflichtfälle für Semantik:** `unknown` gegenüber `false`, null Objekte, Überlappung ohne Stopursache, bewegtes Ego, unbekannte Route, gemeldeter sicherer Rückraum, naher lateraler Akteur ohne Spurzuteilung, unzugeordnete Ampel, fehlendes/veraltetes Bild. Künstliche Änderungen als Gegenfaktentests markieren und nicht als neue unabhängige Ereignisse zählen.
5. **Messen:** Inputtokens nach Anwendung des Chat-Templates, Bildtokens separat soweit verfügbar, Outputtokens, Parse-/Schemagültigkeit, fachliche Referenzübereinstimmung und konkrete Evidenzfehler. Aufgewärmte Laufzeit, TTFT/Prefill soweit instrumentiert und Decodingzeit getrennt; mindestens gleiche Wiederholungszahl pro Bedingung. Keine TTFT aus bloßer Gesamtlaufzeit erfinden.
6. **Erst danach kürzen:** Zunächst Instruktionen oder Schemapräsentation einzeln ändern; Feldreduktion und neue Outputcodes zuletzt. Die gewählte Endvorlage einfrieren und nur dann auf zurückgehaltenen Ereignissen prüfen.

Als **eigene vorläufige praktische Hürde**, nicht als Literaturwert, kann man eine deutliche Einsparung wie mindestens 30 % echte Texttokens gegenüber der ausgewählten bisherigen Referenz anstreben. Sie ist nur zusammen mit unverändertem fachlichem Mindestverhalten sinnvoll. Bei vernachlässigbarer Laufzeitverbesserung trotz weniger Texttokens prüfen, ob Bildverarbeitung oder Ausgabe die Gesamtlaufzeit dominiert. Bei ungefähr 35 Fällen zählen Einzelfehler und gepaarte Fallauswertung mehr als eine scheinbar präzise große Prozentzahl.

## 7. Nächste Schritte, Grenzen und tatsächlich ausgeführte Prüfungen

**Priorität 1:** Den hier beschriebenen flachen Datenvertrag abschließend festlegen: feste Blockreihenfolge, konkrete Lücken, Einheiten, `unknown`, Listenabbildung und wiederholte Belegzeilen. **Priorität 2:** A als neue versionierte Darstellungsvariante mit gleicher Faktenbasis testen. **Priorität 3:** Den festen Instruktions-/Antwortanteil separat kürzen. Das sind Empfehlungen für einen anschließenden Umsetzungsauftrag.

Recherche und Repository-Lesen sind ausgeführt; neue Promptdateien, Codeänderungen, Downloads, Trainings- oder Inferenzläufe sind nicht ausgeführt. Alle Templates im Report sind eigene Designskizzen. Es gibt noch keinen gemessenen Tokengewinn des Entwurfs, keine Qualitätsmessung auf diesem Modell und keine lokale Geschwindigkeitszusage. Das konkrete Zielmodell und dessen Kontext-/Bildbedingungen bleiben für die spätere Evaluation festzulegen.

Die Literatur macht den Aufbau aus festen Satzschablonen gut begründbar. Wissenschaftliches Neuheitspotenzial läge eher in einer sorgfältigen Untersuchung von **Kompressionsgrad, erhaltener Unsicherheitssemantik und Entscheidungsqualität an realen Edge Cases** als im bloßen Ersetzen verschachtelten JSONs durch Textzeilen. Der kleine Korpus erlaubt eine begrenzte Offline-Studie; daraus folgt keine gemessene Sicherheit im geschlossenen Fahrregelkreis.
