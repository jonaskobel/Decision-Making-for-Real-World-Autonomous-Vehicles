# Jev und System-One-Modelle: realistischer Studienumfang

**Planung mit Publikationsziel:** Die übergreifende [Forschungs- und Paper-Roadmap](../PAPER_ROADMAP.md) ordnet Jev neben weiteren möglichen Beiträgen ein und priorisiert konkrete Forschungsfragen und Experimente für die verbleibenden acht Wochen.

**Stand: 11. November 2026.** Diese Recherche korrigiert die bisherige Verwechslung: Gemeint ist **Jev von TypeSafe AI**, nicht JEPA. Die frühere Recherche zu Repräsentations- und Weltmodellen steht separat unter [JEPA_BACKGROUND.md](JEPA_BACKGROUND.md). Grundlage sind öffentliche Primärquellen, der vorhandene Projektcode und die neuen Randbedingungen: ungefähr **acht Wochen, 35 Edge Cases, maximal eine RTX A6000 oder das vorhandene MacBook Pro**. Es wurden keine neuen Modelle installiert, trainiert oder vermessen und keine Szenendaten an eine API geschickt.

## 1. Konkrete Empfehlung

**Realistisch ist eine vergleichende Fallstudie mit vortrainierten Modellen ohne eigenes Modelltraining.** Untersucht wird, ob ein Modell mit festem Entscheidungsraum bei denselben Szenen brauchbare Interpretationen schneller liefert als das vorhandene generative VLM. Die wissenschaftliche Leistung liegt in Szenenrepräsentation, klarer Aufgabenstellung, Annotation, fairem Vergleich und Fehleranalyse.

Eine passende Forschungsfrage lautet:

> Wie verändern typisierte Entscheidungen gegenüber generativer VLM-Ausgabe die Qualität, Enthaltung und Antwortzeit bei der Interpretation realer Verkehrssondersituationen, und welchen Zusatznutzen hat das Kamerabild gegenüber strukturierten Wahrnehmungsdaten?

Der Kernumfang sollte sein:

1. Eine vorhandene Pipeline, ein festes Datenformat und ein Entscheidungszeitpunkt pro unabhängigem Fall.
2. Ein vorhandenes lokales VLM und genau ein System-One-Kandidat.
3. Vier Szenenklassen als Hauptaufgabe; das bestehende Manöverschema als nachrangige Untersuchung.
4. Vergleich von Fakten allein mit Fakten plus identischem Kamerabild.
5. Fachliche Qualität, Umgang mit unbekannten Informationen und gemessene Antwortzeit.

Ein eigenes Jev, ein neues Weltmodell, umfangreiches VLM-Finetuning und die vollständige Integration in einen fahrenden Autoware-Stack gehören nicht in diesen Restumfang. Ein sehr kleines Finetuning wäre technisch möglich, mit 35 Fällen aber stark von Überanpassung und der Aufteilung der Fälle abhängig. Es ist hier keine notwendige Voraussetzung für einen sinnvollen Beitrag.

## 2. Was Jev tatsächlich ist

TypeSafe beschreibt Jev als Modell, das einen Zustand und abgegrenzte Fragen verarbeitet und **typisierte Entscheidungen mit Wahrscheinlichkeiten** zurückgibt. Es verfasst keine freien Antworten oder Begründungstexte. Dokumentiert sind `Choice`, `Score`, `Noul` und `Box`. „System One“ ist die Bezeichnung des Anbieters für diesen Modelltyp; die Aussage, Jev sei das erste solche Modell, ist eine Anbieterpositionierung und keine hier unabhängig belegte Prioritätsbehauptung. [TypeSafe: System One](https://docs.typesafe.ai/concepts/system-one)

Für dieses Projekt passt vor allem `Choice`: Die möglichen Klassen werden vorgegeben, das Ergebnis wählt eine davon. Die Frage, ob das Fahrzeug lokal behindert wird oder verkehrsbedingt wartet, muss dadurch nicht als langer Text generiert werden. **Formale Typkonformität bedeutet jedoch keine fachlich richtige Verkehrsbewertung.** Auch bei einer zulässigen Klasse kann die Interpretation falsch sein.

Die aktuelle Modelldokumentation nennt **`jev-1.14.0`** und **`jev-1.13.0`**; `jev-latest` verweist derzeit auf 1.14. Beide nehmen Text und Bilder an, `Box` setzt 1.14 voraus. Für reproduzierbare Versuche eine Versions-ID festschreiben. Kundenspezifisches Finetuning beziehungsweise LoRA wird für das gehostete Jev nicht angeboten; Anpassung erfolgt über Zustand, Instruktionen und Kriterien. [TypeSafe: Models](https://docs.typesafe.ai/models)

Der dokumentierte Zugang ist eine **gehostete API**. In den geprüften offiziellen Quellen wurden keine herunterladbaren Jev-Modellgewichte oder eine öffentliche Anleitung für lokale Inferenz gefunden. Ein offenes Python-SDK ist keine Veröffentlichung der Modellgewichte. Deine A6000 beschleunigt deshalb einen Aufruf des gehosteten Jev nicht. [Offizielles Python-SDK](https://github.com/typesafe-ai/typesafe-sdk-python), [API-Zugang](https://docs.typesafe.ai/concepts/system-one)

**Wichtig für den Bildversuch:** TypeSafe kennzeichnet Bildverarbeitung und `Box` ausdrücklich als experimentell („Dreamer-ready“). Bildanfragen benötigen aktuell den Header `TypeSafe-Danger-Zone-Images: true`. Die Dokumentation nennt PNG/JPEG, begrenzte Bildabmessungen und mögliche Änderungen zwischen Releases. Für eine Studienarbeit ist das ein untersuchbarer Prototyp; die experimentelle Eigenschaft gehört in die Methodik. [TypeSafe: Images](https://docs.typesafe.ai/images)

## 3. Modelle und Hardware: was kommt infrage?

Die lokale Systemabfrage ergab **MacBook Pro, Apple M4, 16 GB gemeinsamer Arbeitsspeicher**. Bei der genannten A6000 wird die **RTX A6000 mit 48 GB GDDR6** angenommen. Gemeinsamer Mac-Arbeitsspeicher und dedizierter GPU-Speicher sind unterschiedliche Ressourcen. [NVIDIA: RTX A6000](https://www.nvidia.com/en-us/products/workstations/rtx-a6000/)

| Kandidat | Zugang und Eingaben | Eignung für diese Arbeit | Aufwandsschätzung |
|---|---|---|---|
| **TypeSafe Jev 1.14** | API; strukturierter Text, experimentell auch Bilder | Direktester Test des vom Nutzer gemeinten Modells. Kein eigenes Training. Mac/A6000 nur für Datenvorbereitung und Client. | Gering bis mittel: Adapter und Auswertung; Zugang und Bildpfad früh prüfen. |
| **Vorhandenes Qwen3.5 9B** | Im Projekt als MLX-Modell; Fakten und Bild | Verbindliche lokale Vergleichsbasis. Zusätzlich eine Ausgabe nur der Szenenklasse statt des langen bisherigen JSON testen. | Gering auf dem Mac; CUDA-Backend für die A6000 ist zusätzliche Arbeit. |
| **AutoTrust Decider Mini 9B, früher JEV-9B** | Unabhängige veröffentlichte Gewichte; Qwen3.5-9B-Basis mit Entscheidungskopf/Adapter; dokumentierter multimodaler Serving-Pfad | Interessantester zusätzlicher **lokaler** Kandidat. Die Modellkarte beschreibt Entscheidungen in einem Vorwärtsdurchlauf. Kein TypeSafe-Jev. Auf der A6000 zunächst Machbarkeit testen. | Mittel bis hoch: anderes Backend und eigener Entscheidungsaufruf; kein unmittelbarer Austausch des MLX-Wrappers. |
| **Laya** | Offene, kleine Text-Entscheidungsmodelle | Optionaler Faktenvergleich. Bildverständnis fehlt; die veröffentlichte Modellkarte berichtet schwache Ergebnisse der Basismodelle bei allgemeinen typisierten Aufgaben ohne Anpassung. Daher keine zentrale Wette mit nur 35 Fällen. | Gering bis mittel für einen Versuch, unklarer Nutzen in der Driving-Domäne. |

Für AutoTrust sind Backbone, Entscheidungskopf und Adapter öffentlich aufgeführt; die Downloadgröße beträgt etwa 18,4 GB. Der Bildpfad ist separat dokumentiert. Die A6000 erscheint dafür als sinnvolle Testplattform; das ist **keine verifizierte Zusage** zu Speicherbedarf, Kernel-Kompatibilität oder Geschwindigkeit. Auf dem 16-GB-Mac passt dieser unquantisierte Download bereits nicht vollständig in den gemeinsamen Arbeitsspeicher. Eine eigene MLX-/Quantisierungsportierung wird deshalb nicht eingeplant. [AutoTrust: Modellkarte](https://huggingface.co/autotrust/JEV-9B), [veröffentlichte Dateien](https://huggingface.co/autotrust/JEV-9B/tree/main)

Laya veröffentlicht unter anderem einen englischen 421M-Checkpoint mit kurzem Kontext. Seine Modellkarte trennt ausdrücklich Basismodelle und auf den eigenen Benchmark angepasste Gewichte; deren Ergebnisse sind keine Zero-Shot-Ergebnisse für Verkehrsszenen. [Laya: Modellkarte und Grenzen](https://huggingface.co/convaiinnovations/laya)

**Auswahlregel:** Ist eine externe API als experimenteller Vergleich zulässig, Jev gegen das vorhandene Qwen testen. Ist vollständig lokale Ausführung eine feste Anforderung, zuerst AutoTrust auf der A6000 prüfen. Nach höchstens drei Arbeitstagen Integrationstest entscheiden, ob es in den Hauptversuch kommt. Scheitert es, bleibt die Arbeit mit dem vorhandenen VLM, begrenzter Ausgabe und Repräsentationsvergleich durchführbar; dann keinen lokalen Jev-Vergleich behaupten.

Als Planungsbudget: etwa **1–3 Arbeitstage für einen technischen Jev-Prototyp**, danach zusätzliche Zeit für gemeinsame Auswertung und Annotation. Beim lokalen Kandidaten den dreitägigen Machbarkeitstest vom vollständigen Adapter unterscheiden; ein erfolgreicher erster Aufruf bedeutet noch keinen fertigen Vergleich. Diese Schätzungen setzen funktionierenden Zugang und die bestehende Pipeline voraus und sind keine Herstellerangaben. Ein eigener neuer Modelltrainingslauf ist für die vorgeschlagene Untersuchung nicht erforderlich.

## 4. Was die 35 Fälle erlauben

Die 35 Edge Cases sind zunächst ein **Fallkorpus**, nicht automatisch ein Trainingsdatensatz. Für jede Szene müssen zuerst fachliche Referenzen erstellt oder geprüft werden. Die bestehenden `relevance.reasons` sind durch die Pipeline abgeleitete Selektionsgründe, keine Ground Truth für Stopursache oder Manöverqualität.

Mit diesem Umfang sind realistisch:

- ein reproduzierbarer Machbarkeitsvergleich auf realen, gezielt ausgewählten Sondersituationen;
- eine Analyse typischer Fehler, fehlender Informationen und sinnvoller Enthaltung;
- ein Vergleich von Eingabevarianten und Latenzen auf genau diesem Korpus;
- ausgewählte qualitative Beispiele mit Pipeline-Plot, Input und Modellergebnis.

Nicht ableitbar sind allgemeine Verkehrssicherheit, belastbare seltene Fehlerraten oder breite Generalisierung. Ein Fehler verändert die Trefferquote bei 35 Fällen bereits um ungefähr **2,9 Prozentpunkte**, bei 28 Testfällen um **3,6 Prozentpunkte**. Mehr Wiederholungen derselben Anfrage verbessern die Laufzeit- und Stabilitätsmessung, erhöhen aber nicht die Zahl unabhängiger Verkehrssituationen.

### Empfohlene Aufteilung

Wenn die Fälle noch nicht zum Prompt-Tuning verwendet wurden: beispielsweise **7 Entwicklungsfälle und 28 eingefrorene Testfälle**. Auf Ereignis-/Aufnahmeebene gruppieren; benachbarte Frames oder Varianten derselben Situation dürfen nicht auf beide Mengen verteilt werden. Die tatsächlich verfügbare Zahl unabhängiger Ereignisse kann dadurch unter 35 liegen.

Wenn alle 35 Fälle bereits die bisherigen Prompts beeinflusst haben, ist eine nachträgliche Aufteilung kein unberührter Test. Dann entweder neue unabhängige Fälle reservieren oder die Arbeit ausdrücklich als explorative Fallstudie mit diesem Entwicklungsbezug berichten. Wenige unberührte Fälle sind methodisch wertvoller als viele fast identische Frames.

Die Referenz sollte die **aus dem jeweiligen Modellinput vertretbare Interpretation** bewerten. Eine nachträglich bekannte wahre Stopursache ist eine andere Zielgröße. Für die Bildablation ist eine aus dem Bild erkennbare Ursache bewusst zusätzliche Evidenz; festhalten, welche Referenzen ohne Bild überhaupt erkennbar sind. Bei mehreren vertretbaren Antworten ein zulässiges Antwortset dokumentieren. Möglichst eine zweite Person einen Teil der Annotation unabhängig prüfen lassen und Uneinigkeiten festhalten.

## 5. Input: die bestehende Pipeline weiterverwenden

Die relevanten Schnittstellen sind bereits vorhanden:

| Vorhandene Komponente | Aufgabe im Versuch |
|---|---|
| [`ScenePipeline`](../../src/scene_pipeline/pipeline.py) | Erzeugt synchronisierte Samples und Plot-Ausgaben aus den Szenen. |
| [`SampleData.to_dict()`](../../src/scene_pipeline/types.py) | Liefert strukturierte Fakten einschließlich Egozustand, ausgewählten Objekten, unbekannten Werten und Qualitätsinformationen. |
| `LLMSample.image_jpeg` | Bereits ausgewähltes Kamerabild; für beide Modelle dieselbe Bildquelle verwenden. |
| [`semantic_advisor_v1`](../../experiments/system_prompts/semantic_advisor_v1.md) | Enthält die vorhandenen Regeln zur Interpretation der Evidenz. |
| [`semantic_maneuvers_v1`](../../experiments/actions/semantic_maneuvers_v1.yaml) | Definiert vier Szeneninterpretationen und neun Manöverkandidaten. |
| [`ModelRunner`](../../src/llm_pipeline/inference/runner.py) | Vorhandener Ausführungs- und Zeitmessrahmen; für einen typisierten Backendpfad ist ein Adapter nötig. |

Jev benötigt keine gelernte numerische Tensorrepräsentation deiner Objekte. Der aktuelle Zustand kann als JSON-Objekt übergeben werden. Der Anbieter trennt dabei **`state` als Evidenz** von **`instructions` und `criteria` als Frage und Antwortdefinitionen**. Mehrere Fragen sehen denselben Zustand, werden aber unabhängig beantwortet. [TypeSafe: State](https://docs.typesafe.ai/concepts/state)

Für den ersten Versuch das vorhandene vollständige Faktenformat verwenden. Danach höchstens eine fest definierte kompakte Version vergleichen. Erhalten bleiben müssen Einheiten, Koordinatenkonvention, `null`, Auswahlqualität, Bildalter und die Unterscheidung zwischen geometrischer Überlappung und nachgewiesener Ursache. Werte nahe einem Entscheidungsschwellwert nicht durch starke Rundung über die Grenze verschieben.

**Geschwindigkeit ist kein Gefahrenlabel:** `slow`, `medium` und `fast` können quantitative Angaben ergänzen, ersetzen aber nicht Abstand, Richtung und möglichen Konflikt. Ein langsames Objekt kann den Korridor blockieren; ein schnelles seitliches Objekt muss keinen Konflikt darstellen. Unbegründete Begriffe wie „slow = ungefährlich“ würden eine zu prüfende Entscheidung bereits in den Input schreiben.

## 6. Prompt und konkrete Anfrage

Für Jev wird der bisherige lange Chat-Systemprompt in wenige Evidenzregeln und klar definierte Kriterien übersetzt. Ein eigenes Chat-`system`-Feld ist in der hier verwendeten Schnittstelle nicht vorgesehen. Die Regeln müssen in der jeweiligen Frage wirksam sein; eine andere parallel gestellte Frage übernimmt deren Ergebnis nicht automatisch.

Der folgende **Anfrageentwurf führt keinen API-Aufruf aus**. Er verwendet das heutige Sample als Fakteninput, ohne ein Bild anzuhängen:

```python
state = sample.data.to_dict()
state["camera"]["attached_to_prompt"] = False

criteria = {
    "LOCAL_OBSTRUCTION_LIKELY":
        "Evidence favors a local obstacle or activity over ordinary traffic waiting.",
    "TRAFFIC_RELATED_WAITING_LIKELY":
        "Evidence favors a queue, signal, yielding, or other traffic-related waiting.",
    "NO_RELEVANT_OBSTRUCTION":
        "The supplied evidence supports no relevant obstruction.",
    "UNKNOWN":
        "The supplied evidence does not support any other interpretation.",
}

request = {
    "model": "jev-1.14.0",
    "state": state,
    "questions": {
        "scene_interpretation": {
            "type": "choice",
            "instructions": (
                "Classify the scene using only supplied evidence. "
                "null means unknown. Selected objects do not describe the entire road. "
                "Corridor overlap does not establish the stopping cause. "
                "Use UNKNOWN when evidence is insufficient."
            ),
            "criteria": criteria,
        }
    },
}
```

Dies ist eine neue begrenzte Aufgabe und noch nicht die vollständige bisherige Manöverantwort. Die Choice-API nimmt Kriterien als Zuordnung von Label zu Beschreibung entgegen und liefert unter der Frage-ID die Auswahl und deren Verteilung zurück. [TypeSafe: Choice](https://docs.typesafe.ai/primitives/choice)

Für Fakten plus Bild wird `image_jpeg` über den dokumentierten Asset-/SDK-Bildpfad hinzugefügt und `attached_to_prompt` passend gesetzt. Der vorhandene Metadateneintrag `camera.status="available"` überträgt für sich noch kein Bild. Ein Bild im gemeinsamen `state` genügt; es muss nicht in jeder Frage wiederholt werden. [TypeSafe: Images](https://docs.typesafe.ai/images)

Für das VLM dieselben Evidenzregeln, Klassendefinitionen und Fakten verwenden. Für den kontrollierten Vergleich reicht beispielsweise die Ausgabe `{"scene_interpretation": "UNKNOWN"}`. Die bisherige vollständige JSON-Antwort kann als zusätzliche Referenz dienen; ein Vergleich ausschließlich gegen lange Begründungen würde Entscheidungsmodell und Ausgabeumfang miteinander vermischen.

## 7. Output und weitere Verwendung

Ein **fiktiver, gekürzter** Jev-Antwortausschnitt könnte so aussehen; die Zahlen sind keine Messung:

```json
{
  "answers": {
    "scene_interpretation": {
      "type": "choice",
      "choice": "UNKNOWN",
      "probabilities": {
        "LOCAL_OBSTRUCTION_LIKELY": 0.20,
        "TRAFFIC_RELATED_WAITING_LIKELY": 0.20,
        "NO_RELEVANT_OBSTRUCTION": 0.10,
        "UNKNOWN": 0.50
      }
    }
  }
}
```

Das Programm übernimmt die gewählte Klasse in die Versuchsauswertung und speichert zusätzlich Verteilung, Modellversion, Anfrageversion und Laufzeit. `UNKNOWN` ist eine semantische Entscheidung bei unzureichender Evidenz; ein Timeout ist ein technischer Fehler. Beide getrennt zählen.

Ein anschließender Manöverversuch kann die bestehenden neun Empfehlungen als weitere `Choice` verwenden. Objektbezüge oder feste Prüfcodes lassen sich durch zusätzliche abgegrenzte Fragen erfassen; eine freie Begründung erzeugt Jev nicht. Die heutige siebenteilige Antwort darf deshalb nicht durch erfundene oder pauschal leere Felder als vollständig gleichwertig ausgegeben werden. Für den Hauptvergleich einen separaten kleinen Ausgabevertrag festlegen.

Werden Interpretation und Manöver parallel abgefragt, kann die Manöverfrage nicht auf das gerade berechnete Interpretationsergebnis zugreifen. Beide sehen nur den Zustand. Widersprüche sind möglich und müssen geprüft werden. Eine tatsächlich abhängige zweite Frage benötigt einen weiteren Aufruf oder eine deterministische Verknüpfung im Code.

Der Ausgang bleibt eine **semantische Interpretation beziehungsweise ein zu prüfender Manöverkandidat**. Trajektorien, Zulässigkeit, Rückraum und Kollisionsprüfung sind Aufgaben des Fahrplaners. Fehlende Spur- und Karteninformationen werden durch ein schnelleres Modell nicht ergänzt.

Bei Choice ist `confidence` laut Anbieter aus der Wahrscheinlichkeitsverteilung abgeleitet, kein unabhängiger zweiter Beleg. Eine hohe Zahl ist kein Nachweis der Zuverlässigkeit in dieser Driving-Domäne. Mit dem kleinen Korpus keine umfangreiche Kalibrierung fitten und deren Güte auf denselben Fällen behaupten. [TypeSafe: Confidence](https://docs.typesafe.ai/confidence)

## 8. Wie stark kann die Latenz sinken?

Der Anbieter nennt für Jev **70–500 ms** und erklärt den Vorteil mit paralleler Entscheidungsausgabe statt autoregressiver Textgenerierung. Das sind **Anbieterangaben für eigene Aufgaben und Messbedingungen**, keine Messungen deiner Bildanfragen aus Deutschland. Die Einführung weist selbst auf kurze Eingaben und den US-Westküsten-Standort ihrer Messungen hin. [TypeSafe: Einführung und Benchmark-Einordnung](https://typesafe.ai/blog/introducing-system-one-models-and-jev)

Die veröffentlichten Workflow-Evaluationen behandeln unter anderem Rechnungen, Kundendienst und Sicherheitsvorfälle. Ihre Referenzlabels basieren auf einem Konsens anderer großer Modelle. Sie belegen keine Leistung auf deinen Verkehrsszenen. [TypeSafe: Workflow Evals](https://evals.typesafe.ai/)

Für die Arbeit die Quellenarten unterscheiden: Die hier ausgewerteten Jev-Quellen sind Anbieter-Dokumentation und Anbieter-Evaluationen; die lokalen Alternativen sind veröffentlichte Modellkarten beziehungsweise Softwareprojekte. Die Verfügbarkeit eines Checkpoints ist damit belegbar, seine Eignung für deine Aufgabe muss der eigene Versuch zeigen. Gegenüber einer unabhängigen, begutachteten Driving-Evaluation haben diese Quellen einen anderen Aussageumfang.

Im vorhandenen Projekt liegen 24 historische Ergebnisse mit `elapsed_s` zwischen **28,066 und 58,191 Sekunden** vor. Sie umfassen nur drei Szenen pro Modell-/Template-Kombination und haben noch `draft`-Referenzen. Die Zahl misst Bildverarbeitung und Generierung innerhalb des Modellaufrufs, nicht den gesamten Weg vom Sensor bis zur Entscheidung. Sie ist ein Ausgangspunkt, kein fair gemessener Jev-Speedup. Details und Herkunft stehen in der [ersten Recherche](../README.md).

**Plausible Erwartung:** Eine begrenzte direkte Entscheidung kann deutlich schneller sein. **Offene Frage:** Welche Antwortzeit und welche fachliche Qualität bleiben bei deinen Fakten, Bildern, Klassen und deiner Netzwerkverbindung tatsächlich übrig? Auch das vorhandene VLM kann durch die stark verkürzte Ausgabe schneller werden; genau diese Gegenprobe gehört zum Versuch.

Für die Auswertung drei Zeitgrenzen getrennt festlegen:

| Zeit | Beginn und Ende |
|---|---|
| Vorbereitung | Vorliegendes Sample → fertig vorbereitete Modellanfrage einschließlich Bildvorbereitung. |
| Backend-Antwort | Fertige Anfrage → vollständige Antwort; bei Jev einschließlich Netzwerk, Upload, Dienst und Antwortübertragung. |
| Gesamtzeit pro Entscheidung | Vorliegendes Sample → validierter, verwendbarer Entscheidungsausgang. |

Bei lokaler GPU-Ausführung für korrekte Messgrenzen synchronisieren. Modellladen separat ausweisen und für den Hauptvergleich im Speicher halten. Warm-up, Bildauflösung, Tokens, Ausgabelänge, Fehler und Wiederholungsversuche protokollieren. Für Jev die Retry-Einstellungen festhalten und Timeouts im Ergebnis belassen. Median und p95 berichten; bei wenigen Messungen den p95 vorsichtig interpretieren. Ein schneller Median belegt keine harte Echtzeitgarantie.

Ein Cloudvergleich misst die **praktische Gesamtsystemleistung**, keinen isolierten Architekturvorteil auf identischer Hardware. Ein lokaler Vergleich auf derselben A6000 wäre dafür kontrollierter. Auch dort unterscheiden sich gegebenenfalls Training und Gewichte; „nur die Ausgabeart verursacht den Unterschied“ wäre ohne weitere Kontrolle zu stark.

## 9. Kleiner, aussagekräftiger Versuchsplan

### Verbindlicher Hauptversuch

| Bedingung | Modell | Input | Output |
|---|---|---|---|
| A | vorhandenes Qwen 9B | Fakten | eine Szenenklasse |
| B | vorhandenes Qwen 9B | Fakten + Bild | eine Szenenklasse |
| C | ausgewählter System-One-Kandidat | dieselben Fakten | dieselbe Szenenklasse |
| D | derselbe System-One-Kandidat | dieselben Fakten + dasselbe Bild | dieselbe Szenenklasse |

Jev oder der lokale Kandidat wird früh ausgewählt; nicht beide als Pflichtumfang aufnehmen. Falls der lokale Kandidat den Bildtest nicht besteht, ist die vollständige multimodale Gegenüberstellung nicht erfüllt. Dann Faktenvergleich und Qwen-Bildablation getrennt berichten.

Zusätzlich eine einfache Referenz wie `always UNKNOWN` und, soweit die Entwicklungsdaten es erlauben, eine Mehrheitsbaseline ausweisen. So wird sichtbar, ob ein Modell mehr leistet als häufige Enthaltung oder die häufigste Klasse. Die Menge `UNKNOWN` darf nicht automatisch als fachlicher Fehler zählen, wenn genau diese Antwort aus den Daten gerechtfertigt ist.

**Messgrößen:**

- Fachliche Übereinstimmung mit der Referenz; zusätzlich Konfusionsmatrix und Klassenanzahlen. Macro-F1 nur mit transparenter Behandlung fehlender und sehr kleiner Klassen.
- Anteil fachlich unbegründeter Festlegungen bei fehlender Evidenz, besonders zu Stopursache, Spurzuordnung und Signalbezug.
- Rate `UNKNOWN`, Fehlerquote unter den festgelegten Antworten sowie Anteil korrekt gelöster Fälle insgesamt. So wird eine Methode, die immer ausweicht, nicht scheinbar überlegen.
- Schema-/Parsingfehler, technische Fehler und Widersprüche zwischen zusätzlich abgefragten Teilentscheidungen.
- Median, p95 und Verteilung der Antwortzeiten; Variabilität bei wiederholten Anfragen.

Bei 28 Testfällen, vier Bedingungen und drei Wiederholungen ergeben sich **336 Modellaufrufe**, zuzüglich Entwicklung und Warm-up. Die Wiederholungen dienen insbesondere Laufzeit und Antwortstabilität. Die Zahl unabhängiger Testfälle bleibt 28. Die Auswertung bleibt gepaart nach Fall, damit nicht unterschiedliche Szenenschwierigkeit als Modellunterschied erscheint.

**Nur wenn der Hauptversuch steht:** bestehende neun Manöverkandidaten mit zulässigen Antwortsets auswerten oder eine kompakte Faktenrepräsentation ergänzen. Vier Prompt-Templates × mehrere Modellgrößen × alle Backends × Finetuning würde den Umfang unnötig ausweiten.

## 10. Acht Wochen bis zur Abgabe

| Woche | Konkretes Ergebnis |
|---|---|
| **1** | Fragestellung und vier Szenenklassen festlegen; 35 Fälle nach unabhängigen Ereignissen inventarisieren; Referenzen und Datenaufteilung beginnen. API-Zugang beziehungsweise lokales Serving mit wenigen Entwicklungsfällen prüfen. |
| **2** | Genau einen System-One-Kandidaten auswählen; kleinen Adapter, gemeinsames Eingabeformat und Zeitmessung fertigstellen. Instruktionen an den Entwicklungsfällen prüfen, danach einfrieren. Methodik bereits schreiben. |
| **3** | Annotationen abschließen; vier Bedingungen zunächst als Pilot auf Entwicklungsdaten ausführen. Kritische Fehler im Versuchsaufbau beheben, ohne Testantworten zum Tuning zu verwenden. |
| **4** | Eingefrorenen Hauptversuch ausführen; Antworten, technische Fehler und Laufzeiten vollständig speichern. |
| **5** | Gepaarte Auswertung, Konfusionsmatrix, Laufzeitdiagramme und Fehlerkategorien. Nur begründete technische Wiederholungen; inhaltliche Änderungen als neuen explorativen Versuch kennzeichnen. |
| **6** | Ergebnis- und Diskussionsteil schreiben; wenige repräsentative Szenen mit Pipeline-Plots und Modelloutputs erläutern. Eine optionale Zusatzfrage nur bei ausreichendem Puffer. |
| **7** | Gesamte Arbeit überarbeiten, Quellen und Reproduzierbarkeit prüfen, Feedback einarbeiten. |
| **8** | Puffer, finale Abbildungen, Abgabe und kurze Demo. |

Falls Jev-Zugang oder lokales Modell in Woche 2 nicht zuverlässig funktionieren, die externe Integration beenden und den geplanten Repräsentations-/Ausgabevergleich auf dem vorhandenen VLM durchführen. Dadurch bleibt eine abschließbare Arbeit erhalten. Ein negatives Ergebnis des System-One-Piloten kann als Machbarkeitsbefund dokumentiert werden.

## 11. Die aktuellen Knackpunkte

| Punkt | Konsequenz für die Arbeit |
|---|---|
| **Prompttemplate** | Begriffe und Evidenzregeln präzisieren; gleiche Aufgabe für beide Modelle. Keine Gefahr aus `slow/medium/fast` allein ableiten. Jev verwendet Fragen/Kriterien statt freier Textantwort. |
| **Inferenzzeit** | Kurze VLM-Ausgabe als faire Baseline; dieselben Bilddaten und definierte Zeitgrenzen. Cloudlaufzeit einschließlich Netzwerk berichten. |
| **Modellauswahl** | Ein bestehendes VLM plus ein früh überprüfter Entscheidungskandidat genügen. Jev selbst ist öffentlich als API dokumentiert; lokale Alternativen separat benennen. |
| **Daten und Annotation** | 35 Fälle als kleine Fallstudie behandeln. Szenengruppen, bisherige Promptentwicklung, Mehrdeutigkeit und Referenzstatus offenlegen. |
| **Informationsgrenzen** | Unbekannte Spur-/Karten-/Rückraumdaten bleiben unbekannt. Selektionslabels sind keine Stopursachen oder Sicherheitslabels. |
| **Integration** | Datenerzeugung und Plotting wiederverwenden; neuer typisierter Output braucht einen klaren kleinen Vertrag. Keine vollständige Gleichwertigkeit mit dem bisherigen Begründungs-JSON vortäuschen. |

Die tragfähige Studienleistung ist damit: **ein sauberer, reproduzierbarer Qualitäts-Latenz-Vergleich an realen Edge Cases mit vorhandener Pipeline**. Ein schnelleres Modell ist eine zu prüfende Hypothese; das Ergebnis muss weder ein eigenes Training noch ein positives Jev-Ergebnis enthalten, um wissenschaftlich nützlich zu sein.
