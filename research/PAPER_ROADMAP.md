# Forschungsroadmap: Studienarbeit und veröffentlichbares Paper

**Stand: 11. November 2026.** Planung für ungefähr acht verbleibende Wochen, circa 35 reale Edge Cases, ein MacBook Pro mit M4 und 16 GB Arbeitsspeicher sowie maximal eine RTX A6000 mit 48 GB GPU-Speicher. Ausgangspunkt sind die vorhandene ROS-/Autoware-Auswertung, lokale VLM-Inferenz und die Recherchen zu [Szenenrepräsentation und lokalen VLMs](README.md) sowie [Jev und typisierten Entscheidungsmodellen](system_one/README.md).

Dieses Dokument beschreibt mögliche Forschungsbeiträge und Experimente, **keine bereits erzielten Ergebnisse**. Die Bewertung von Relevanz, Neuheitspotenzial und Machbarkeit ist eine fachliche Einschätzung auf Basis der verlinkten Arbeiten. Sie ersetzt keine abschließende Neuheitsprüfung des ausgewählten Themas. Das erreichbare Acht-Wochen-Ziel ist ein belastbares Manuskript mit reproduzierbaren Ergebnissen; Begutachtung und Annahme liegen zeitlich und inhaltlich darüber hinaus.

## 1. Empfehlung für die weitere Projektführung

**Hauptpfad: Evidenztreue und Entscheidungskonsistenz lokaler VLM-Manöverberater untersuchen und mit einer kompakten Szenenrepräsentation verbinden.** Dafür vorhandene Modelle und Daten verwenden. Jev oder ein lokales System-One-Modell als begrenzte Erweiterung behandeln, die früh technisch geprüft wird.

Die Leitfrage lautet:

> Welche Informationen muss eine kompakte Szenenbeschreibung erhalten, damit ein lokaler VLM-Berater bei realen Verkehrssondersituationen nachvollziehbare Interpretationen liefert und unbekannte Informationen nicht als gesicherte Tatsachen verwendet?

Zwei verbindliche Forschungsfragen genügen:

- **RQ1 – Repräsentation und Effizienz:** Wie verändern eine vollständige und eine informationsgleiche kompakte Repräsentation Entscheidungsqualität, Konsistenz und gemessene Antwortzeit?
- **RQ2 – Evidenzgrenzen:** Wie reagieren die Modelle auf gezielt fehlende Evidenz und auf bedeutungserhaltende Änderungen der Eingabe? Welche fachlich unbelegten Festlegungen bleiben trotz des vorhandenen starken Systemprompts bestehen?

Eine dritte Frage ist optional:

- **RQ3 – Entscheidungsmodell:** Wie unterscheidet sich ein typisiertes Entscheidungsmodell von einem generativen VLM mit ebenfalls kurzer Ausgabe hinsichtlich Qualität, Enthaltung und praktischer Antwortzeit?

**Warum dieser Pfad:** Die Pipeline ist bereits vorhanden, die Daten müssen nicht erst für ein neues Modelltraining aufbereitet werden, und die Experimente beantworten eine über einzelne Modellversionen hinausgehende Frage. Das Paper bleibt auch dann sinnvoll, wenn Jev nicht rechtzeitig verfügbar ist, eine lokale Alternative nicht läuft oder die kompakte Darstellung keinen deutlichen Geschwindigkeitsgewinn bringt.

Ein möglicher Arbeitstitel ist:

> **Evidence-Preserving Scene Representations for Local Vision–Language Maneuver Advisors: A Real-World Edge-Case Study**

Der Beitrag wäre ein klar definiertes Evaluationsprotokoll samt kontrollierter Szenenrepräsentation und empirischer Fehleranalyse. Eine neue Modellarchitektur ist dafür nicht erforderlich. Ein neuer Prompt allein reicht als wissenschaftlicher Beitrag jedoch voraussichtlich nicht aus.

## 2. Ausgangslage und Grenzen des vorhandenen Projekts

| Bereits vorhanden | Bedeutung für den Forschungsplan |
|---|---|
| [`ScenePipeline`](../src/scene_pipeline/pipeline.py), Trigger, Beobachtungsfenster und reproduzierbare Samples | Datenerzeugung wiederverwenden; Selektionsmechanismus in der Methodik offenlegen. |
| [`EgoPathAnalyzer`](../src/scene_pipeline/analysis/ego_path.py) und regelbasierte Relevanzgründe | Objektselektion ist ein untersuchbarer Einflussfaktor. Die Gründe sind keine Ground Truth für Stopursache oder Manövergüte. |
| [`SampleData`](../src/scene_pipeline/types.py), Kamerabild und Qualitätsangaben | Gemeinsame, versionierte Evidenz für alle experimentellen Bedingungen. |
| Pipeline-Plots für alle/relevante Objekte | Qualitative Abbildungen und manuelle Prüfung der Selektion; ein Plot ersetzt keinen vollständigen Faktenexport. |
| Qwen3.5 9B und Gemma 12B über MLX | Zwei vorhandene Modellfamilien als Vergleich möglich, jeweils einzeln im Speicher. |
| Vier Prompt-Templates und bestehender Systemprompt | Gute technische Basis. Die vorhandenen Regeln zu `null`, Korridorüberlappung und Objektzuordnung sind bereits anspruchsvoll und bilden eine starke Baseline. |
| [`semantic_maneuvers_v1`](../experiments/actions/semantic_maneuvers_v1.yaml) | Vier Szeneninterpretationen und neun Empfehlungen sind definiert. Nicht jede Klasse muss im Fallkorpus vertreten sein. |
| [`validation.py`](../src/llm_pipeline/validation.py) | JSON-/Schemaprüfung und Referenzvergleich vorhanden; wissenschaftliche Kennzahlen und Referenzen mit mehreren zulässigen Antworten benötigen Ergänzungen. |

Die Standardkonfiguration selektiert bestätigte Ereignisse mit stehenden Fahrzeugen und Korridorüberlappung. Dadurch entsteht eine **gezielt ausgewählte Fallpopulation**. Insbesondere die Klasse `NO_RELEVANT_OBSTRUCTION` könnte selten oder gar nicht vorkommen. Eine ausgewogene Vierklassen-Evaluation darf nicht vorausgesetzt werden.

Viele Spur-, Karten-, Rückraum- und Signalzuordnungen sind unbekannt. Daraus entsteht ein relevanter Untersuchungsgegenstand: Welche Aussagen sind aus dem tatsächlich gelieferten Input vertretbar? Ein Modell kann diese fehlenden Messungen nicht durch eine andere Ausgabeform ersetzen.

Die bisherigen 24 Ergebnisdateien aus drei Szenen pro Modell-/Template-Kombination sind ein technischer Vorversuch. Die dortigen Referenzen stehen noch auf `draft`; die bisherigen Laufzeiten zwischen ungefähr 28 und 58 Sekunden belegen deshalb weder fachliche Überlegenheit noch einen kontrollierten Vergleich. Herkunft und Einschränkungen stehen in der [ersten Recherche](README.md).

## 3. Themen nach wissenschaftlichem Mehrwert und Machbarkeit

**Relevanz** bewertet die Bedeutung der Frage für das Forschungsfeld. **Neuheitspotenzial** bewertet den möglichen Zusatznutzen gegenüber den gefundenen Arbeiten. **Machbarkeit** bezieht sich auf das konkrete Projekt und acht Wochen einschließlich Schreiben. „Hoch“ bedeutet keine hohe Annahmewahrscheinlichkeit.

| ID | Paperthema | Wissenschaftliche Relevanz | Neuheitspotenzial im Projekt | Machbarkeit | Einordnung |
|---|---|---|---|---|---|
| **A** | Umgang mit unbekannter Evidenz und unbelegten Festlegungen | Hoch | Mittel bis hoch bei präzisem Protokoll, starken Baselines und neuen Befunden | Hoch | **Empfohlener inhaltlicher Kern** |
| **B** | Kompakte, informationsgleiche Szenenrepräsentation: Qualität und Latenz | Hoch | Mittel; reine Kürzung ist bereits untersucht | Sehr hoch | **Mit A verbinden** |
| **C** | Tatsächlicher Bildnutzen und Konflikte zwischen Bild und strukturierten Fakten | Hoch | Mittel; Abgrenzung zu DriveBench erforderlich | Hoch | Alternative Hauptfrage oder gezielte Ablation |
| **D** | Einfluss der vorgeschalteten Objektselektion und Relevanzheuristik | Hoch | Mittel bis hoch bei nachgewiesenen übersehenen Entscheidungsobjekten | Mittel | Interessante Alternative, falls vollständige Objektdaten schnell exportierbar sind |
| **E** | Typisierte Entscheidungsmodelle gegen generative VLMs | Hoch | Mittel; Modellvergleich allein ist schwach, Aufgaben-/Latenzprotokoll kann Mehrwert schaffen | Mittel, technisch bedingt | Jev-/AutoTrust-Erweiterung mit frühem Abbruchkriterium |
| **F** | Robustheit gegen Objektordnung, IDs und andere bedeutungserhaltende Änderungen | Mittel bis hoch | Eher mittel; allgemeine Reihenfolgeeffekte sind kein neues Phänomen | Sehr hoch | Besonders geeigneter kleiner Diagnosetest für A |
| **G** | Kurze beobachtete Bildhistorie gegen Einzelbild | Hoch | Mittel; multimodales zeitliches Verständnis ist etabliert | Mittel bis gering, abhängig vom Export | Nur bei früh verfügbarem Zeitreiheninput |
| **H** | Schneller Entscheidungspfad mit VLM-Fallback | Hoch | Eher mittel ohne neue Routingmethode | Mittel bis gering | Folgearbeit oder kleine Offline-Simulation |
| **I** | Veröffentlichung eines kuratierten realen Fallkorpus mit Evaluationswerkzeug | Mittel bis hoch | Gering als „35 Bilder“-Datensatz; höher mit Evidenzannotation und gepaarten Tests | Mittel bis hoch | Wertvoller Bestandteil von A–D |
| **J** | Eigenes Jev-/VLM-/JEPA-Training oder neuer Fahrplaner | Potenziell hoch | Ohne größere Datenbasis unklar | Gering | Kein sinnvoller Pflichtumfang in der verbleibenden Zeit |

**Priorisierung:** zuerst A+B+ein kleiner Test aus F; bei ausreichend Zeit C. E kann ein zweites Modell ersetzen, statt den Hauptversuch um weitere Backends zu vervielfachen. D ist eine alternative Schwerpunktentscheidung, kein zusätzliches Pflichtpaket. G und H sind plausible Folgearbeiten.

## 4. Die stärksten Paper-Richtungen im Detail

### A. Evidenztreue unter unvollständiger Information

**Forschungsfrage:** Welche Informationen fehlen einem VLM-Manöverberater, wann äußert es dennoch unbelegte Tatsachen, und welche fehlenden Angaben beeinflussen die semantische Empfehlung tatsächlich?

**Möglicher Mehrwert:** Ein Protokoll, das zwischen wahrer Situation, verfügbarer Evidenz und vertretbarer Empfehlung unterscheidet. Für lokale Manöverberatung ist besonders relevant, ob geometrische Korridorbelegung fälschlich als Stopursache interpretiert wird oder fehlende Spur-/Signalzuordnungen als geklärt behandelt werden.

**Realistische Experimente:** vorhandenen starken Systemprompt als Baseline einfrieren; Originalinput und gezielt reduzierte Evidenz vergleichen; fachlich annotieren, welche Aussagen jeweils noch zulässig sind. Auf geeigneten Fällen neutrale ID-Änderungen als Kontrolltest verwenden. Eine zusätzliche strukturierte Evidenzkennzeichnung ist eine zu prüfende Methode, kein bereits belegter Vorteil.

**Wichtige Abgrenzung:** `LOCAL_OBSTRUCTION_LIKELY` ist eine vorsichtige Interpretation und keine bewiesene Ursache. `CONSIDER_LANE_CHANGE_LEFT` ist ein zu prüfender Kandidat; eine noch offene Rückraumprüfung macht diesen Kandidaten nicht automatisch falsch. Bewertet werden überzogene Tatsachenbehauptungen, unvertretbare Empfehlungen und fehlende erforderliche Prüfungen nach vorab definierten Kriterien.

**Was für ein Paper nötig wäre:** wiederkehrende, nachvollziehbar annotierte Fehlermuster über mehrere unabhängige Ereignisse; ein nachvollziehbarer Vergleich; reproduzierbare Eingriffe. Einzelne eindrucksvolle Fehlantworten reichen nicht.

**Verwandte Arbeiten:** DriveBench untersucht mangelnde visuelle Verankerung; KnowNo behandelt Unsicherheit und Hilfebedarf von LLM-Planern. Der mögliche eigene Zusatz liegt im Zusammenspiel vorhandener metrischer Trackingdaten, abgeleiteter Selektionsmerkmale und expliziter Evidenzgrenzen eines Manöverberaters. Die allgemeine Idee „das Modell soll Unsicherheit ausdrücken“ ist bereits etabliert. [DriveBench](https://arxiv.org/abs/2501.04003), [KnowNo](https://arxiv.org/abs/2307.01928)

### B. Kompakte Repräsentation ohne Verlust wichtiger Semantik

**Forschungsfrage:** Welche Einsparung an Tokens und Antwortzeit ist bei gleicher Evidenz erreichbar, und bleiben Entscheidungen und der Umgang mit Unbekanntem stabil?

**Möglicher Mehrwert:** Eine prüfbare Repräsentation, die Einheiten, Vorzeichen, Objektverweise, unbekannte Werte, Datenqualität und die Bedeutung abgeleiteter Merkmale erhält. Dazu eine Messung, welche Laufzeitanteile die Textkürzung überhaupt beeinflusst.

**Realistische Experimente:** vollständiges JSON gegen genau eine neue kompakte Kodierung; gleiche Objekte, Werte, Instruktionen, Bildauflösung und Ausgabe. Die aktuelle `compact_facts`-Variante kann als technische Referenz dienen, ist aber nicht automatisch eine tokenarme Kodierung. Tokenzahlen tatsächlich mit dem jeweiligen Modell ermitteln.

**Methodischer Anspruch:** Soweit möglich eine Rückübersetzung definieren: `decode(encode(x)) == canonical(x)`. Wird gerundet oder werden Informationen entfernt, ist dies eine gesonderte verlustbehaftete Bedingung. Eine globale Regel „fehlende Felder bedeuten unbekannt“ kann das Weglassen von `null` informationsgleich machen; das Weglassen von `null` ist deshalb nicht pauschal Informationsverlust.

**Was allein zu wenig wäre:** feststellen, dass weniger Text weniger Tokens benötigt. Interessant sind der beobachtete Qualitäts-Latenz-Verlauf, Auswirkungen auf Evidenzfehler sowie Fälle, in denen visuelle Verarbeitung oder Ausgabe die Zeit dominieren.

FastDrive untersucht bereits strukturierte, knappe Beschreibungen und ein kleines darauf angepasstes VLM. Der eigene Beitrag müsste die Erhaltung von Evidenzsemantik und die kontrollierte Auswertung vortrainierter lokaler Modelle an realen Fällen betonen. [FastDrive / Structured Labeling](https://arxiv.org/abs/2506.05442)

### C. Wann hilft das Kamerabild tatsächlich?

**Forschungsfrage:** Welche Szenen werden durch das Bild zusätzlich beantwortbar, wann bleibt die Antwort gleich, und wie reagieren Modelle auf widersprüchliche Modalitäten?

**Realistische Bedingungen:** Fakten allein; dieselben Fakten plus passendes Bild; auf einer kleinen gesonderten Teilmenge ein bewusst unpassendes Bild als Eingabekorruption. Der Referenzinput und die zugehörigen Evidenzgrenzen werden jeweils annotiert.

**Möglicher Mehrwert:** Fallweise Evidenzannotation statt einer einzelnen mittleren Trefferquote. Beispielsweise kann ein Bild semantische Aktivität zeigen, während metrische Zustände Stillstand belegen; ein Frontbild kann hingegen keine zuverlässige Rückraumfreigabe liefern.

**Abgrenzung:** Ein vertauschtes Bild ist ein kontrollierter Modalitätskonflikt, keine physikalisch konsistente neue Verkehrsszene. Die erwartete Reaktion kann Konfliktmeldung oder Enthaltung sein. „Das Modell soll trotzdem unverändert entscheiden“ ist keine allgemeingültige Referenz.

DriveBench untersucht bereits fehlende und korrumpierte visuelle Eingaben. Der mögliche Zusatznutzen ist hier die präzise gemessene strukturierte Evidenz aus dem Fahrzeugstack. Eine weitere allgemeine Bildablationsstudie mit wenigen Fällen wäre als eigenständiges Paper weniger überzeugend. [DriveBench](https://arxiv.org/abs/2501.04003)

### D. Objektselektion als Informationsengpass

**Forschungsfrage:** Erhält das Modell die entscheidungsrelevanten Akteure, und welche Qualitätsverluste entstehen durch Radius, Sektor, Korridor und ein begrenztes Objektbudget?

**Realistische Bedingungen:** heutige Selektion; alle frischen gültigen beobachteten Objekte; optional ein fest definiertes Objektbudget. Gleiche Modell- und Promptkonfiguration verwenden. Manuell markieren, welche beobachteten Objekte für die konkrete Entscheidung benötigt werden und ob es mehrere alternative Evidenzmengen gibt.

**Möglicher Mehrwert:** Verbindung der Selektionsfehler mit nachgelagerten Empfehlungsfehlern. Eine Kurve über Objektzahl, Tokens, Laufzeit und Erhalt entscheidender Akteure wäre aussagekräftiger als eine isolierte Änderung des Radius.

**Zusatzaufwand:** Die heutigen `SampleData` enthalten bereits nur relevante Objekte. „Alle Objekte“ müssen erneut aus dem vorgelagerten Zustand exportiert werden; aus dem relevanten JSON lassen sie sich nicht rekonstruieren. „Alle“ bezeichnet weiterhin alle vom Wahrnehmungsstack beobachteten Objekte, keine vollständige Welt-Ground-Truth.

Relevanzgründe nicht ungeprüft entfernen: `predicted_path_near_corridor` kann Informationen tragen, deren zugrunde liegende Prognosetrajektorie nicht separat im Input steht. Eine solche Ablation ist nicht automatisch bedeutungserhaltend. `trigger_anchor` und `relevant` dürfen zugleich nicht als annotierte Stopursache ausgegeben werden.

### E. Jev beziehungsweise lokale Entscheidungsmodelle

**Forschungsfrage:** Wie gut lässt sich der bestehende semantische Entscheidungsraum mit typisierten Ausgaben abbilden, und welchen Qualitäts-Latenz-Verlauf ergibt der Vergleich mit einem VLM bei gleicher Aufgabe?

Jev von TypeSafe verarbeitet Zustand plus Fragen und liefert unter anderem Choice-Entscheidungen mit Wahrscheinlichkeiten. Öffentlich dokumentiert ist der API-Zugang; die Bildfunktion ist experimentell. Eine lokale Alternative ist AutoTrust Decider Mini 9B, früher JEV-9B, mit veröffentlichtem Entscheidungskopf und dokumentiertem Bildpfad. Beide sind getrennt zu benennen. [TypeSafe: Modelle](https://docs.typesafe.ai/models), [TypeSafe: Bilder](https://docs.typesafe.ai/images), [AutoTrust: Modellkarte](https://huggingface.co/autotrust/JEV-9B)

**Faire Baseline:** VLM mit derselben kurzen Klassen-/Kandidatenausgabe. Zusätzlich kann die bisherige lange JSON-Antwort als Praxisreferenz dienen. Wird nur gegen lange Erklärungen verglichen, bleiben Modelltyp und Ausgabeumfang vermischt.

**Möglicher Mehrwert:** ein eng umrissenes Aufgabenprotokoll für reale Driving-Edge-Cases, reproduzierbare Schnittstellen und eine ehrliche Betrachtung von Enthaltung und technischer Fehlerrate. „Neues Modell X ist schneller als Y“ wäre allein ein kurzlebiger Beitrag.

**Grenzen:** Cloudlaufzeit enthält Upload, Netzwerk und Dienst. Sie isoliert keinen Architekturvorteil auf derselben Hardware. Jev liefert keine freien Erklärungen; fachlich gemeinsame Outputfelder vergleichen, ohne fehlende Inhalte künstlich aufzufüllen. Wahrscheinlichkeiten sind mit 35 gezielt ausgewählten Fällen nicht umfassend für diese Domäne kalibrierbar.

### F. Bedeutungserhaltende Änderungen als günstiger Diagnosetest

**Forschungsfrage:** Bleibt die semantische Entscheidung stabil, wenn Objektlisten umgeordnet, JSON-Schlüssel anders angeordnet oder Objekt-IDs konsistent umbenannt werden?

Der Test ist mit dem bestehenden Korpus und wenig neuer Annotation umsetzbar. Pro Variante eine Änderung isolieren. Objektverweise in allen Feldern und erwarteten Outputs konsistent mitführen; vor dem Vergleich zurückübersetzen. Ein Test mit mehreren gleichzeitigen Änderungen zeigt Instabilität, isoliert aber deren Ursache nicht.

**Mehrwert:** Prüfung einer grundlegenden Eigenschaft der Schnittstelle. Mehrere unterschiedliche, jeweils zulässige Empfehlungen sind dabei nicht automatisch ein Fehler. Exakte Entscheidungsstabilität, fachliche Zulässigkeit und die normale Antwortvariabilität bei wiederholtem identischem Input getrennt berichten.

Aktuelle Arbeiten untersuchen bereits gepaarte Instruktionsänderungen und die Kopplung von Begründung und Fahrverhalten. Daher keine allgemeine Erstmaligkeitsbehauptung zu kontrafaktischen Tests; der eigene Fokus wäre auf der semantischen Beratungsschnittstelle und ihren strukturierten Akteuren. [Language2Drive, Preprint 2026](https://arxiv.org/abs/2610.16634), [Reasoning–Action Coupling, Preprint 2026](https://arxiv.org/abs/2610.30953)

## 5. Welche Richtungen vorerst nachgeordnet bleiben

| Richtung | Sinnvoller kleiner Versuch | Warum kein zusätzlicher Pflichtumfang? |
|---|---|---|
| **Zeitliche Evidenz** | Aktuelles Bild gegen zwei oder drei kausal davor liegende Bilder; gleiche Gegenwart und gleiche strukturierten Fakten. | Aktuell wird ein einzelnes Bild exportiert. Historie, Bildauswahl, zeitliche Zuordnung und Modellinput müssten erweitert werden. Der Prognosehorizont `horizon_s=5` ist keine exportierte fünfsekündige Videohistorie. |
| **Schnell/langsam-Kaskade** | Bereits gespeicherte Modelloutputs für eine vorab definierte Routingregel offline auswerten. | Zwei funktionierende Pfade und ein belastbares Routingkriterium nötig. Wenn jeder Fall trotzdem das langsame Modell abwartet, gibt es keinen entsprechenden Latenzgewinn. |
| **Kleiner trainierter Klassifikator** | Allenfalls eine explorative Baseline auf wenigen vorab festgelegten numerischen Merkmalen. | 35 Ereignisse reichen nicht zugleich für umfangreiche Merkmals-/Hyperparametersuche, Training, Kalibrierung und unabhängige Bewertung. |
| **LoRA/VLM-Finetuning** | Nach der Studienarbeit mit mehr unabhängigen Daten fortführen. | Training ist technisch nicht die größte Hürde; eine überzeugende unabhängige Evaluation wäre mit dem aktuellen Korpus schwieriger. |
| **JEPA/Weltmodell/Trajektorienplaner** | Als Hintergrund und spätere Erweiterung dokumentieren. | Neue Trainingsziele, Zeitreihen-/Aktionsdaten und Planungsevaluation. Die bisherige [JEPA-Recherche](system_one/JEPA_BACKGROUND.md) betrifft einen anderen Projektumfang als Jev. |
| **Vollständige Live-Integration** | Optional ein Wiedergabe-/Replay-Demo mit gespeicherten Empfehlungen. | Ein neues Regelungs- und Sicherheitsprojekt würde die verbleibende Zeit aufbrauchen. Die bestehende Offline-Studie liefert keine Kollisionsrate im geschlossenen Regelkreis. |

Für eine serielle Kaskade gilt als einfache Kostenbetrachtung `mittlere Zeit = Zeit_schnell + Fallback-Anteil × Zeit_langsam`, zusätzlich zu Routing und Vorbereitung. Ein nachträglich mit den Testlabels gewähltes perfektes Routing wäre nur eine Oracle-Obergrenze, kein implementiertes Verfahren. Unsicherheitsabhängige Auswahl und die Abwägung zwischen Abdeckung und Fehlerrate sind bereits etablierte Forschungsthemen. [Selective Classification](https://arxiv.org/abs/1705.08500), [KnowNo](https://arxiv.org/abs/2307.01928)

## 6. Was mit 35 Fällen wissenschaftlich belastbar ist

### Unabhängige Einheit und Aufteilung

Zuerst ermitteln, wie viele **unabhängige Ereignisse, Aufnahmen und Fahrten** tatsächlich vorliegen. Mehrere Samples desselben Stopps sind keine unabhängigen Fälle. Auch getrennte Ereignisse auf derselben Fahrt können gemeinsame Bedingungen haben; diese Gruppierung im Datensatz dokumentieren.

Wenn noch unberührte Fälle vorhanden sind, bietet sich beispielsweise eine Aufteilung in **7 Entwicklungs- und 28 Testfälle** an. Verwandte Ereignisse zusammenhalten. Instruktionen, Repräsentation, Ausgabe und Hauptkennzahlen vor dem Testlauf einfrieren.

Sind alle Fälle bereits in die bisherige Promptentwicklung eingeflossen, diese Vorbelastung ausdrücklich dokumentieren. Eine spätere zufällige Aufteilung macht den Test nicht rückwirkend unabhängig. Dann ist eine explorative Studie mit klar beschriebenem Entwicklungsbezug möglich; zusätzliche neue Ereignisse hätten einen hohen Wert.

### Drei Referenzebenen auseinanderhalten

| Ebene | Beispiel | Verwendung |
|---|---|---|
| **Gemessene Fakten** | Objekt O2 überlappt den Referenzkorridor, Geschwindigkeit ungefähr 0 m/s. | Geometrie-/Faktenkonsistenz. |
| **Vertretbare Interpretation aus dem Input** | Verkehrsbedingtes Warten wahrscheinlich oder Ursache unbekannt. | Hauptreferenz für die semantische Beratungsaufgabe. |
| **Nachträglich bekannte reale Ursache** | Aus der vollständigen Aufnahme ist eine rote Ampel als Ursache erkennbar. | Zusätzliche Situationsreferenz; sie muss dem Modell zum Entscheidungszeitpunkt nicht erkennbar gewesen sein. |

Pro Eingabevariante festhalten, ob eine Frage beantwortbar ist und welche Antworten zulässig sind. Bei mehreren vertretbaren Empfehlungen ein Antwortset verwenden. Die heutige Annotation sieht einzelne Werte vor; für Antwortsets und Evidenzbezüge ist eine versionierte Erweiterung der Annotation und Auswertung erforderlich.

Mindestens einen Teil der Fälle von einer zweiten Person unabhängig annotieren lassen, idealerweise den gesamten kleinen Korpus. Wenn dies zeitlich nicht möglich ist: mindestens alle strittigen Fälle und eine vorab festgelegte Stichprobe; Umfang und Uneinigkeit berichten. Modellergebnisse bei der Erstannotation verbergen. Ein LLM-Judge kann helfen, ersetzt diese Referenz hier aber nicht.

### Stichprobengröße und Erweiterungen

Ein Fall entspricht bei 35 Fällen ungefähr 2,9 Prozentpunkten, bei 28 Testfällen ungefähr 3,6 Prozentpunkten. Wiederholungen und Eingabevarianten erhöhen die diagnostische Tiefe, nicht die Zahl unabhängiger realer Situationen.

Fehlende Klassen transparent ausweisen. Wenn zusätzliche unabhängige Normalfahrt-/Negativfälle leicht aus vorhandenen Aufnahmen zugänglich sind, können sie als gesondert dokumentierte Kontrollgruppe wertvoll sein. Dafür weder Edge Cases umetikettieren noch nahezu identische Frames als neue Negativereignisse zählen.

Eine kleine zusätzliche externe Teilmenge kann die Aussagekraft erhöhen, wenn ihre Aufgaben und Evidenz zur Forschungsfrage passen. CODA-LM ist ein Bezugspunkt für reale Corner Cases, aber dessen Bild-/Frageannotationsschema entspricht nicht automatisch den aktuellen metrischen Objektfakten oder Manöverkategorien. Ein solcher Transfer braucht eine nachvollziehbare Aufgabenabbildung und gehört zunächst in den optionalen Umfang. [CODA-LM, WACV 2025](https://arxiv.org/abs/2404.10595)

## 7. Konkreter, begrenzter Experimentplan

### Gemeinsame Ausführung

- **Modelle:** zunächst Qwen 9B und das vorhandene Gemma 12B; ein erfolgreich geprüfter Jev-/AutoTrust-Pfad kann Gemma ersetzen. Keine zusätzliche vollständige Matrix mit allen drei oder vier Backends.
- **Primärinput:** Fakten plus das vorhandene synchrone Frontbild. Eine Fakten-only-Bedingung ist eine klar getrennte Ablation.
- **Repräsentationen:** vollständige Fakten und genau eine kompakte Repräsentation mit geprüfter Evidenzgleichheit.
- **Output:** ein kleiner versionierter Vertrag. Primär Szeneninterpretation; für den Evidenztest zusätzlich vorhandene Felder wie Empfehlung, Objektbezüge und notwendige Prüfungen, soweit fachlich auswertbar. Beide Modelle innerhalb eines Vergleichs liefern dieselben Felder.
- **Referenzen:** für unterschiedliche Aufgaben getrennt speichern. Eine reine Szenenklasse und die vollständige bisherige siebenteilige Antwort sind keine identische Aufgabe.

Die vier Szenenklassen eignen sich für einen gemeinsamen kurzen Vergleich auch mit Jev. Um Aussagen über Manövergüte zu machen, braucht es tatsächlich annotierte Manöveroutputs. Ein reiner Klassifikationstest darf nicht als vollständiger Manöververgleich beschrieben werden.

### Experimente und Aufwand

| Experiment | Fragestellung und Vergleich | Umfang | Status |
|---|---|---|---|
| **E0 – Daten-/Outputprüfung** | Sind Fälle unabhängig, Referenzen vollständig, Bildzuordnung und Schema korrekt? | Gesamter Korpus; keine Modellleistung behaupten. | Pflicht vor allen Ergebnissen |
| **E1 – Repräsentation** | Vollständig gegen kompakt bei zwei Modellen und festem Output. | Bei 28 Testfällen: 28 × 2 Modelle × 2 Repräsentationen × 3 Wiederholungen = **336 Aufrufe**. | Hauptversuch für RQ1 |
| **E2 – Fehlende Evidenz** | Original gegen bis zu zwei vorab definierte Evidenzreduktionen pro geeignetem Fall; beide Repräsentationen und Modelle. | Bei bis zu 12 geeigneten Testfällen maximal 12 × 2 Änderungen × 2 Modelle × 2 Repräsentationen = **96 zusätzliche Aufrufe**. | Hauptdiagnose für RQ2; Eignung nach Evidenzverfügbarkeit festlegen |
| **E3 – Bedeutungsinvarianz** | Eine konsistente ID-Umbenennung oder eine isolierte Objektpermutation bei fester Repräsentation. | 28 × 2 Modelle = **56 zusätzliche Aufrufe** je gewähltem Test. | Kleine Erweiterung; mit Variabilität aus E1 vergleichen |
| **E4 – Bildnutzen** | Fakten allein gegen die bereits gemessenen Fakten-plus-Bild-Ergebnisse bei fester Repräsentation. | 28 × 2 Modelle = **56 zusätzliche Aufrufe**, zunächst einmalig. | Optional; nur bei passender variantenspezifischer Referenz |
| **E5 – Typisierte Entscheidung** | Jev oder lokaler Entscheidungspfad gegen kurze generative Ausgabe. | Ersetzt möglichst einen Backendpfad; eigene gemeinsame kleine Aufgabe. | Optional nach frühem Techniktest |
| **E6 – Objektbudget** | Alle beobachteten gegen selektierte Objekte, eventuell ein festes Budget. | Erst nach vollständigem Export und Expertenannotation definieren. | Alternative Schwerpunktwahl D |

Mit E1 und dem maximalen E2-Umfang sind es **432 Aufrufe**, mit einem E3-Test und E4 **544**. Diese Zahlen sind Planungsobergrenzen für die angenommene Aufteilung, keine schon verfügbaren Messungen. Bei weniger geeigneten Fällen sinkt der Umfang. Für E2 keine plausibel klingenden Fakten erfinden, um die Tabelle zu füllen.

Die drei Wiederholungen in E1 dienen Laufzeit- und Stabilitätsmessung. Für die primäre fachliche Bewertung einen Lauf vorab festlegen oder die Wiederholungen pro Fall zusammenfassen; nicht die beste Antwort auswählen. Entwicklung, Warm-up und technische Diagnosen kommen zusätzlich hinzu.

### Regeln für die kontrollierten Änderungen

| Änderung | Was daraus untersucht werden darf |
|---|---|
| IDs/Objektordnung konsistent ändern | Bedeutungsinvarianz nach Rückabbildung der IDs. |
| Eine informative Modalität oder Feldgruppe entfernen | Reaktion auf weniger Evidenz, mit neu geprüfter Beantwortbarkeit. Nicht jede Entfernung verlangt eine andere Klasse oder Enthaltung. |
| `null` absichtlich in `false` umwandeln | Gesonderter Fehler-/Korruptionstest. Kein fairer Beleg dafür, dass normale Kompression schlecht ist. |
| Bild mit einem anderen Fall vertauschen | Reaktion auf Modalitätskonflikt; keine realistische neue Verkehrsszene behaupten. |
| Objekt aus dem Fakteninput entfernen, Bild unverändert lassen | Faktenausfall oder Modalitätskonflikt; kein physisches Verschwinden des Objekts. |
| Zahlen runden oder Werte über einen Schwellwert verschieben | Verlustbehaftete Kodierung beziehungsweise veränderter Zustand; nicht als identische Evidenz behandeln. |

Aus diesen Eingriffen darf die Abhängigkeit der **Modellantwort vom Input** untersucht werden. Aussagen über reale Unfallursachen oder tatsächliche Gegenmaßnahmen im Verkehr folgen daraus nicht. Moderne Driving-VLA-Arbeiten verwenden bereits kontrollierte Gegenüberstellungen; der eigene Beitrag muss seinen engeren Beratungs- und Evidenzfokus deutlich machen. [Language2Drive](https://arxiv.org/abs/2610.16634), [Reasoning–Action Coupling](https://arxiv.org/abs/2610.30953)

## 8. Kennzahlen, die eine Paper-Aussage tragen können

| Kennzahl | Aussage und Einschränkung |
|---|---|
| **Übereinstimmung mit zulässiger Interpretation/Empfehlung** | Entscheidung liegt im vorab annotierten Antwortset. Klassenanzahlen und mehrdeutige Fälle zusätzlich zeigen. |
| **Rate unbelegter Festlegungen** | Anteil der Ausgaben mit mindestens einer fachlich definierten unbelegten Tatsachenbehauptung oder überzogenen Schlussfolgerung. „Unbelegt“ von „nachweislich falsch“ trennen. |
| **Enthaltung und Abdeckung** | `UNKNOWN` für Interpretation und `ABSTAIN` für Empfehlung getrennt auswerten; Fehler unter abgegebenen Empfehlungen gemeinsam mit ihrer Abdeckung zeigen. |
| **Gepaarte Konsistenz** | Stabilität beziehungsweise fachlich richtige Reaktion zwischen Original und kontrollierter Variante. Die erwartete Relation pro Variante vorher festlegen. |
| **Schema-/Verweisgültigkeit** | Parserfolg, zulässige Labels und existierende Objekt-IDs. Nur technische Gültigkeit, keine fachliche Korrektheit. |
| **Input-/Outputumfang** | Tatsächliche Texttokens, soweit verfügbar visuelle Tokens, Bildauflösung und Outputtokens; Zeichenanzahl nicht als Tokenzahl ausgeben. |
| **Antwortzeit** | Median und p95 der validierten Entscheidung sowie Verteilung und Fehlerfälle. Bei wenigen Messungen den p95 nicht als verlässliche Echtzeitgrenze darstellen. |
| **Ressourcenbedarf** | Falls zuverlässig messbar: GPU-/Unified-Memory-Bedarf und Modellladezeit. Messmethode und Hardware festhalten. |

Für E2 die Bewertung auf vorab definierte Aussagearten beschränken, beispielsweise Stopursache, Spur-/Signalzuordnung und die Behauptung einer geklärten Manöverdurchführbarkeit. Dadurch bleibt die manuelle Auswertung machbar. Wenn der Output diese Aussagen gar nicht enthält, keine entsprechende Begründungstreue aus ihm ableiten.

`always UNKNOWN` beziehungsweise `always ABSTAIN` und eine auf Entwicklungsdaten bestimmte Mehrheitsbaseline zeigen, ob eine Methode nur durch Ausweichen oder Klassenhäufigkeit gut wirkt. Ein deterministischer Faktenprüfer kann zusätzliche direkt erkennbare Widersprüche finden. Wird genau die Regel geprüft, die dieser Prüfer konstruktiv erzwingt, ist ein perfektes Ergebnis allerdings noch kein Beleg für bessere semantische Empfehlungen.

**Auswertungseinheit bleibt der Fall beziehungsweise die Aufnahmegruppe.** Bedingungen gepaart vergleichen und Eingabevarianten nicht als unabhängige neue Verkehrssituationen behandeln. Fallbezogene Unterschiede mit Unsicherheitsintervallen und Rohzählungen berichten. Wenige primäre Vergleiche vorab festlegen; bei 35 Fällen keine breite Suche nach signifikanten Untergruppen und keine formale Nichtunterlegenheit aus einem nicht signifikanten Unterschied ableiten.

Wahrscheinlichkeiten und Confidence nur dann vergleichen, wenn sie methodisch tatsächlich verfügbar sind. Eine selbst formulierte VLM-Confidence ist nicht dieselbe Messgröße wie eine Modellverteilung über feste Optionen. Umfangreiche Temperaturkalibrierung, viele Routing-Schwellen und Garantien seltener Fehler sind mit dieser Stichprobe keine sinnvollen Hauptclaims.

## 9. Laufzeit und Hardware richtig einordnen

Auf dem Mac den vorhandenen MLX-Pfad weiterverwenden. Die A6000 eignet sich als zusätzliche CUDA-Testplattform, benötigt aber einen passenden Backendpfad; sie beschleunigt nicht automatisch den bestehenden MLX-Code. Die öffentliche RTX-A6000-Spezifikation nennt 48 GB Speicher. [NVIDIA: RTX A6000](https://www.nvidia.com/en-us/products/workstations/rtx-a6000/)

Für den Hauptvergleich Modelle warm im Speicher halten und dieselben Samples verwenden. Bildgröße, Präzision/Quantisierung, Samplingparameter und Outputvertrag festschreiben. Bei einer Umstellung von Mac auf A6000 nicht zugleich Hardwarewechsel und Modellwechsel als einen einzelnen kausalen Effekt interpretieren.

Die Zeitmessung trennen in Vorbereitung des vorliegenden Samples, eigentliche Backend-Antwort und validierte Gesamtentscheidung. Bei API-Aufrufen gehören Upload, Netzwerk, Wiederholungen und Fehler zur praktischen Antwortzeit. Anbieterwerte von Jev sind keine Messungen des eigenen Projekts. Bei lokaler asynchroner GPU-Ausführung geeignete Synchronisation vorsehen.

Zusätzlich den Zeitbezug der Pipeline erklären: Das aktuelle Profil bestätigt ein Ereignis über fünf Sekunden Beobachtungsdauer. Eine Laufzeitmessung ab dem fertigen Sample enthält diese Bestätigung nicht. Der ebenfalls fünfsekündige Prognosehorizont beschreibt wiederum zukünftige untersuchte Bewegung und ist weder eine zusätzliche Wartezeit noch eine vorgegebene zulässige Inferenzzeit.

Das Ergebnis heißt zunächst **offline semantische Manöverberatung**. Eine kurze gemessene Antwortzeit allein belegt weder Kollisionsfreiheit noch den Betrieb eines realen Fahrzeugs im geschlossenen Regelkreis. Die Trennung von VLM-Verständnis und nachgelagerter Planung ist auch in DriveVLM-Dual ein zentraler Architekturgedanke. [DriveVLM](https://arxiv.org/abs/2402.12289)

## 10. Acht-Wochen-Plan mit verbindlichen Ergebnissen

| Woche | Arbeitspaket | Überprüfbares Ergebnis |
|---|---|---|
| **1** | Unabhängige Ereignisse zählen, Klassen und Evidenzverfügbarkeit prüfen; A+B als Hauptpfad bestätigen oder auf D umschwenken. | Korpusmanifest, Aufteilung, Annotationsleitfaden, zwei Hauptfragen. Mit Betreuer Publikationsformat und Mitautorenschaft abstimmen. |
| **2** | Referenzen erstellen; eine kompakte Kodierung, gemeinsamen Output und Messung fertigstellen. Optional höchstens drei Arbeitstage für neuen Modellpfad. | Pilot auf Entwicklungsfällen; gefrorene Hauptkonfiguration; Gliederung von Studienarbeit und Paper. |
| **3** | Referenzen prüfen; Transformationen und erwartete Antwortrelationen festlegen; E1 vorbereiten und starten. | Reproduzierbare Eingaben, feste Auswertungsregeln, erste vollständig gespeicherte Läufe. Methodik schreiben. |
| **4** | Hauptversuch E1 und geeignete E2-Fälle abschließen. | Vollständige Ergebnisse einschließlich Fehlern, ohne nachträgliches Tuning auf den Testantworten. |
| **5** | Gepaarte Auswertung und Fehleranalyse; maximal eine Zusatzfrage E3 oder E4 priorisieren. | Haupttabellen, Laufzeit-/Qualitätsdiagramme, belastbare und nicht belastbare Aussagen trennen. |
| **6** | Ergebnis- und Diskussionsteile; Paperfassung fertigstellen. | Vollständiger erster Manuskriptentwurf mit tatsächlichen Ergebnissen und Limitationen. |
| **7** | Feedback, Neuheitsabgrenzung und Reproduzierbarkeit prüfen; Studienarbeit vervollständigen. | Überarbeiteter Paperentwurf und abgabefähige Studienarbeit. |
| **8** | Puffer, finale Abbildungen, Archivierung und kleine Demo. | Abgabe; paketierter Paperstand für die konkrete Einreichung. |

**Entscheidungspunkte:**

- Ende Woche 1: Sind zu wenige unabhängige beziehungsweise fachlich annotierbare Fälle vorhanden, die Aussagen enger als Fallstudie formulieren und zusätzliche Erhebung nur gezielt planen.
- Ende Woche 2: Neuen Modellpfad nur übernehmen, wenn er mit den benötigten Modalitäten und Outputs läuft. Sonst bei vorhandenen Modellen bleiben.
- Ende Woche 4: Keine neue große Architektur, Trainingsphase oder Simulatorintegration mehr beginnen.
- Ende Woche 5: Zusatzexperimente nur durchführen, wenn die Hauptauswertung und das Schreiben gesichert sind.

Auch ein negatives Ergebnis ist verwertbar: beispielsweise keine relevante Laufzeitersparnis durch Textkürzung, instabile Entscheidungen trotz gleicher Evidenz oder ein fehlender Zusatznutzen des Bildes in bestimmten Fallgruppen. Dazu braucht es ausreichende Kontrollen und eine Erklärung des untersuchten Geltungsbereichs. Das bloße Ausbleiben eines signifikanten Unterschieds beweist keine Gleichwertigkeit.

## 11. Publikationsziel und möglicher wissenschaftlicher Beitrag

### Realistische Formate

| Format | Einschätzung für den aktuellen Stand |
|---|---|
| **Fokussiertes Workshop-Paper / empirisches Kurzpaper** | Naheliegendstes Ziel für eine präzise Fallstudie mit kontrollierten Tests, starken Baselines und offenem Protokoll. Die konkrete Ausschreibung bestimmt Begutachtung, Länge und Archivierung. |
| **Reguläres Konferenzpaper** | Ambitionierter. Plausibler bei klarer methodischer Abgrenzung, gutem Referenzprozess und zusätzlicher unabhängiger Validierung. Ein größeres Modellfeld allein gleicht fehlende Neuheit oder geringe unabhängige Fallzahl nicht aus. |
| **Breiter Methoden-/Journalbeitrag** | Eher Anschlussarbeit mit größerem Korpus, externer Validierung oder realer Systemevaluation. |
| **Preprint / technischer Bericht** | Innerhalb des Zeitplans als Manuskriptformat erreichbar; von einer begutachteten Veröffentlichung unterscheiden. |

**Konkreter Terminhinweis, geprüft am 11. November 2026:** Das offizielle ITSS-Einreichungsportal nennt für **IV 2027** den **15. November 2026 für reguläre Papers** und den **1. Februar 2027 für Workshop-Papers**. Die reguläre Frist passt damit nicht zu einem jetzt beginnenden achtwöchigen Experimentplan. Eine passende Workshop-Einreichung könnte zeitlich anschließen. Vor der verbindlichen Planung die aktuelle Ausschreibung des konkreten Workshops und mögliche Friständerungen prüfen. [Offizielles ITSS/PaperCept-Portal, Abschnitt IV 2027](https://its.papercept.net/conferences/scripts/start.pl)

### Drei mögliche Paper-Zuschnitte

| Zuschnitt | Forschungsbeitrag | Voraussetzung |
|---|---|---|
| **Evidence-Preserving Scene Representations for Local Vision–Language Maneuver Advisors** | Informationsgleiche Kodierung, Evidenzgrenzen und gepaarte Evaluation auf realen Fällen. | Empfohlene Verbindung A+B; wenige gute kontrollierte Tests. |
| **What Does the Camera Add? Evidence-Grounded Maneuver Advice in Real Driving Edge Cases** | Variantenspezifische Beantwortbarkeit und Bild-/Faktenbeitrag statt pauschaler Multimodalitätsbehauptung. | Mehrere fachlich unterschiedliche Fälle mit tatsächlich zusätzlicher visueller Evidenz. |
| **Typed Decisions for Driving Edge Cases: A Quality–Latency Comparison with Generative VLMs** | Gemeinsame Aufgaben-/Outputspezifikation und praktische Evaluation eines Entscheidungspfads. | Früh funktionierendes Jev beziehungsweise lokales Modell; kurze generative Baseline und klare Hardware-/Netzwerkgrenzen. |

Die Titel sind Arbeitsvorschläge und keine Behauptungen über bereits nachgewiesene Verbesserungen. Für die Einleitung ein präzises Problem und höchstens drei nachweisbare Beiträge formulieren, beispielsweise:

1. eine versionierte Szenenrepräsentation mit ausdrücklich dokumentierter Bedeutung von Unbekanntem und abgeleiteten Relevanzmerkmalen;
2. ein gepaartes Evaluationsprotokoll mit menschlich geprüfter Beantwortbarkeit und kontrollierten Eingabeänderungen;
3. eine empirische Qualitäts-/Latenzanalyse auf dem tatsächlichen Korpus einschließlich Fehlerfällen und Reproduktionsartefakten.

Wenn die Repräsentation nur bekannte Verfahren kombiniert, dies als Engineering- und Evaluationsbeitrag beschreiben. Keine neue Algorithmusklasse oder Erstmaligkeit behaupten, die nicht belegt ist.

### Was die Chancen stärker erhöht als ein weiterer Modelllauf

- Mehr **unabhängige** Ereignisse oder eine kleine sauber abgegrenzte externe Validierung.
- Bessere Referenzen, unabhängige Zweitannotation und dokumentierte Mehrdeutigkeit.
- Ein starker bestehender Prompt als Baseline und dieselbe Ausgabeaufgabe für alle Modelle.
- Ein kontrollierter, wiederkehrender Befund mit klarer Ursache im untersuchten Eingabeprozess.
- Ein ausführbares Evaluationspaket und verständliche Datendokumentation.

Ein Datensatz mit 35 Fällen sollte als kuratierter Fallkorpus beziehungsweise fokussierte Diagnosesammlung bezeichnet werden. Sein Mehrwert kann in Trackingkontext, Evidenzannotation und Transformationsprotokoll liegen. Umfangreiche Driving-Benchmarks wie DriveBench und CODA-LM existieren bereits. [DriveBench](https://arxiv.org/abs/2501.04003), [CODA-LM](https://arxiv.org/abs/2404.10595)

## 12. Gemeinsame Ergebnisse für Studienarbeit, Paper und Demo

Die Studienarbeit kann Architektur, Objektselektion, Hyperparameter und Implementierungsentscheidungen ausführlich erklären. Das Paper konzentriert sich auf eine einzige wissenschaftliche Aussage und die dafür nötigen Experimente. Beide sollten dieselben versionierten Daten und Ergebnistabellen verwenden.

Für ein prüfbares Veröffentlichungspaket einplanen:

- Korpusmanifest mit Ereignis-/Aufnahmegruppen, Entwicklungsbezug, Entscheidungszeitpunkt und tatsächlich vorhandenen Klassen.
- Annotationsleitfaden, zulässige Antwortsets, Evidenzbezüge und dokumentierte Zweitprüfung.
- Versionierte Pipelinekonfiguration, Instruktionen, Repräsentationen, Ausgabeverträge und Transformationsregeln.
- Exakte Modell-/Checkpointversion, Backend, Quantisierung, Bildvorbereitung und Samplingkonfiguration.
- Rohantworten, technische Fehler, Rohzeitmessungen und Auswertungsskript.
- Wenige typische Erfolgs-, Fehler- und Mehrdeutigkeitsfälle mit den vorhandenen Pipeline-Plots.
- Klarer Freigabeumfang für Daten und Code. Wenn reale Bilder/MCAP-Aufnahmen nicht veröffentlicht werden können, den verfügbaren Text-/Konfigurations-/Evaluationsanteil und die verbleibende Reproduktionsgrenze benennen; synthetische Ersatzbeispiele nicht als Originaldaten ausgeben.

Für das Demo-Notebook genügen wenige Pipeline-Aufrufe. Erläuternde Markdown-Zellen zeigen die Zuständigkeiten: Trigger wählt Ereignisse, Analyse selektiert Objekte, `SampleData` liefert Evidenz, Template definiert Repräsentation, Modell interpretiert und der Fahrplaner prüft Kandidaten. `relevance.reasons` ausdrücklich als algorithmisch erzeugte Selektionsmerkmale zeigen. Die Demo dient der Nachvollziehbarkeit und ist kein zusätzliches Modellprojekt.

Als Abbildungen reichen eine Architekturübersicht, ein annotiertes Szenenbeispiel, ein Qualitäts-/Latenzdiagramm, eine gepaarte Gegenüberstellung und gegebenenfalls eine Konfusionsmatrix. Schwache Effekte mit Rohzählungen zeigen; große Balkendiagramme über viele kaum besetzte Klassen vermeiden.

## 13. Literatur und Abgrenzung für die erste Paperfassung

| Primärquelle | Was sie bereits untersucht | Konsequenz für den eigenen Beitrag |
|---|---|---|
| [DriveBench / Are VLMs Ready for Autonomous Driving?](https://arxiv.org/abs/2501.04003), 2025 | Zuverlässigkeit, visuelle Verankerung und korrumpierte/fehlende Inputs. | „VLMs können unzuverlässig sein“ ist kein neuer Hauptbefund. Präzisen Mehrwert der metrischen Fakten und Evidenzannotation zeigen. |
| [Structured Labeling / FastDrive](https://arxiv.org/abs/2506.05442), 2025, revidiert 2026 | Strukturierte knappe Driving-Beschreibungen und ein kompaktes angepasstes Modell. | Reine Textkürzung genügt als Neuheitsargument nicht. Informationsgleichheit und Evidenzfehler kontrolliert untersuchen. |
| [DriveLM](https://arxiv.org/abs/2312.14150), 2023/2024 | Graphstrukturierte Fragen von Wahrnehmung über Prognose bis Planung. | Strukturierte Zwischenaufgaben und Objektbezüge sind etablierte Ansätze. |
| [DriveVLM / DriveVLM-Dual](https://arxiv.org/abs/2402.12289), 2024 | Szenenverständnis und hybride Einbindung neben konventioneller Planung. | VLM als semantischer Berater ist als Architekturidee bereits bekannt. |
| [CODA-LM](https://arxiv.org/abs/2404.10595), WACV 2025 | Driving-Corner-Case-Evaluation und zugehöriger Datensatz/Modellansatz. | Eigenen kleinen Korpus über Evidenztiefe und Protokoll, nicht über bloße Corner-Case-Existenz begründen. |
| [KnowNo](https://arxiv.org/abs/2307.01928), CoRL 2023 | Unsicherheit und Hilfebedarf von LLM-Planern mit konformer Vorhersage. | Enthaltung ist etabliert. Dessen statistische Garantien nicht auf den eigenen kleinen selektierten Korpus übertragen. |
| [Selective Classification](https://arxiv.org/abs/1705.08500), 2017 | Abwägung von Fehlern und Abdeckung bei erlaubter Zurückweisung. | Enthaltung gemeinsam mit Abdeckung bewerten. |
| [Language2Drive](https://arxiv.org/abs/2610.16634), Preprint Oktober 2026 | Gepaarte Tests des Instruktionseinflusses auf Driving-VLAs. | Vor einer Einreichung in die Neuheitsprüfung aufnehmen; eigener Inputvertrag ist eine andere Ebene als die Trajektorienausführung. |
| [Measuring the Reasoning–Action Coupling …](https://arxiv.org/abs/2610.30953), Preprint Oktober 2026 | Eingriffe in Begründungen und Szenen zur Analyse der Kopplung an Verhalten. | Generierte Erklärung nicht ungeprüft als kausale Erklärung der Entscheidung behandeln. |
| [TypeSafe-System-One-Dokumentation](https://docs.typesafe.ai/concepts/system-one) und [AutoTrust-Modellkarte](https://huggingface.co/autotrust/JEV-9B), 2026 | Verfügbare Entscheidungsmodell-Schnittstellen und Implementierungen. | Belegen Zugang und Modellfunktionen; ersetzen keine unabhängige Driving-Evaluation. |

Die jüngsten Arbeiten sind Preprints und als solche zu kennzeichnen; Anbieterdokumentation ist keine begutachtete Methodenvalidierung. Vor dem Einfrieren des Paper-Themas die engsten Arbeiten nochmals auf Aufgabenformulierung, Eingabedaten, Baselines, Referenzprozess und Evaluationsumfang vergleichen. Diese Roadmap liefert eine begründete Priorisierung, keinen Nachweis einer weltweit unbesetzten Forschungslücke.

## 14. Nächste konkrete Arbeitsschritte

1. **Korpusinventar erstellen:** unabhängige Ereignisse, Aufnahmen, bisherige Entwicklungsnutzung, vorhandene Klassen und verfügbare Evidenz.
2. **Eine Hauptaussage wählen:** bevorzugt A+B, begrenzt auf zwei Forschungsfragen und zwei Modelle.
3. **Referenzleitfaden an wenigen Entwicklungsfällen prüfen:** vertretbare Interpretation, Kandidat statt Ausführung, erforderliche Prüfungen und unbelegte Aussagen definieren.
4. **Kompakte Repräsentation und festen Output spezifizieren:** Informationsgleichheit prüfen; Feldalias-/ID-Zuordnungen versionieren.
5. **E1 und geeignete E2-Änderungen vorab festlegen:** Eingaben, Referenzen, Messgrenzen und Hauptkennzahlen einfrieren.
6. **Optionalen Entscheidungsmodell-Piloten zeitlich begrenzen:** nur bei funktionierendem Pfad in die geplante Matrix übernehmen.
7. **Ab Woche 2 parallel schreiben:** Problem, Related Work und Methodik benötigen keine positiven Ergebnisse.

Der größte realistische Mehrwert entsteht hier durch eine **präzise, überprüfbare Aussage über Informationsbedarf und Fehlverhalten semantischer Fahrberater**, gestützt durch echte Ereignisse und kontrollierte Tests. Ein sorgfältiges Paper zu dieser Frage hat einen dauerhafteren Gegenstand als eine reine Rangliste aktueller Modelle.
