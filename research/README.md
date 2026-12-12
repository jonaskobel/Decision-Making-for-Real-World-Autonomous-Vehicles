# Literaturrecherche: präzise Szenenbeschreibung und schnelle lokale VLM-Entscheidungen

**Recherche- und Projektstand: 11. November 2026.** Gegenstand ist die vorhandene Implementierung in diesem Repository. Neue Modelle wurden für diese Recherche weder heruntergeladen noch ausgeführt. Laufzeitangaben zum eigenen Projekt stammen aus vorhandenen Ergebnisdateien; Angaben zu fremden Systemen aus den verlinkten Primärquellen.

**Korrigierte zweite Recherche:** [Jev, System-One-Entscheidungsmodelle und der realistische Studienumfang](system_one/README.md) behandelt Jev von TypeSafe AI, lokale Alternativen, Input/Output und Latenz sowie einen Acht-Wochen-Plan mit 35 Edge Cases. Jev wurde zuvor fälschlich mit JEPA in Verbindung gebracht; die gesonderte [JEPA-Hintergrundrecherche](system_one/JEPA_BACKGROUND.md) bleibt zur Einordnung erhalten.

**Weiterführung mit Publikationsziel:** Die [Forschungs- und Paper-Roadmap](PAPER_ROADMAP.md) bewertet mögliche Themen nach Relevanz, Neuheitspotenzial und Acht-Wochen-Machbarkeit und konkretisiert Forschungsfragen, Versuche, Referenzannotation und Veröffentlichungspaket.

**CUDA-Modellrecherche vom 29. November 2026:** [FastVLM, Alpamayo 1.5 VQA und Dolphins](FASTVLM_ALPAMAYO_DOLPHINS.md) dokumentiert Einsatzzwecke, mögliche Wrapper, Eingaben und Vorverarbeitung, RTX-5080-Grenzen sowie den Vergleich kurzer und mehrsekündiger Frontkamera-Historien für Alpamayo. Die Integrationen sind Vorschläge; es wurden dafür keine Modellgewichte heruntergeladen oder Benchmarks ausgeführt.

## 1. Die wichtigsten Ergebnisse für diese Forschungsarbeit

Die passende Forschungsfrage lautet: **Wie beeinflussen Szenenrepräsentation, Prompt-Aufbau und Modellgröße die Qualität und Latenz einer lokalen multimodalen Manöverempfehlung?** Die aktuelle Architektur eignet sich dafür: numerische Wahrnehmungsdaten und ein Kamerabild werden mit einem begrenzten Aktionsraum kombiniert; die eigentliche Trajektorienplanung bleibt außerhalb des LLM.

Die engsten Bezugspunkte sind:

1. **[FastDrive / Structured Labeling](https://arxiv.org/html/2506.05442v1):** kompakte strukturierte Beschreibungen und ein kleines, darauf trainiertes VLM. Besonders relevant für den Vergleich zwischen JSON, Fließtext und kurzen Objektzeilen.
2. **[DriveVLM-Dual](https://arxiv.org/html/2402.12289v3) und [Senna](https://arxiv.org/html/2410.22313v1):** semantische Entscheidungen mit VLM, präzise und häufige Planung mit einem separaten Fahrsystem. Besonders relevant für die geplante Rolle neben Autoware.
3. **[FastVLM von Apple](https://github.com/apple-aiml-research/ml-fastvlm):** effiziente Bildverarbeitung und veröffentlichte Apple-Silicon-Modelle. Besonders relevant für die lokale Modell- und Laufzeitfrage.
4. **[SmolVLA](https://huggingface.co/blog/smolvla), [OpenVLA-OFT](https://arxiv.org/html/2502.19645v1) und [FlashDrive](https://arxiv.org/html/2608.12932v1):** weniger visuelle Tokens, kurze beziehungsweise anders erzeugte Ausgaben, Wiederverwendung und asynchrone Verarbeitung. Die Methoden sind übertragbare Ideen; ihre Geschwindigkeiten sind keine Vorhersage für diesen Mac und diesen JSON-Output.
5. **[DriveBench](https://drive-bench.github.io/):** plausible Antworten belegen noch keine visuelle Verankerung. Bildnutzen, Formatgültigkeit, fachliche Qualität und Laufzeit müssen getrennt gemessen werden.

**Priorität im eigenen Projekt:** erst die Messung und Schemazuverlässigkeit verbessern, dann eine tatsächlich kompakte Repräsentation und kleinere Modelle testen. Eine kürzere Objektbeschreibung allein adressiert nur einen Teil des aktuellen Inputs.

## 2. Was das Projekt aktuell umsetzt

### 2.1 Aufgabe und Datenfluss

Die implementierte Verarbeitung ist eine **Offline-Pipeline für aufgezeichnete ROS-/Autoware-Szenen**. Sie sucht bestätigte Ereignisse mit stehenden Fahrzeugen, erstellt daraus reproduzierbare Samples und vergleicht Prompt- und Modellvarianten. Der Systemprompt beschreibt das LLM als semantischen Manöverberater; eine durchgehende Live-Regelung des realen Fahrzeugs ist damit noch nicht implementiert.

```mermaid
flowchart LR
    A[ROS-Bag / MCAP] --> B[ScenePipeline]
    B --> C[Trigger und EpisodeManager]
    C --> D[Bestätigtes SceneWindow]
    D --> E[EgoPathAnalyzer]
    E --> F[SummaryBuilder / SampleData]
    E --> G[ScenePlotter: all / relevant]
    F --> H[LLMSample + Kamerabild]
    H --> I[PromptBuilder + TemplateManager]
    I --> J[Lokales VLM über MLX]
    J --> K[JSON-Empfehlung + Validierung]
```

Die wichtigsten Implementierungsstellen:

| Zuständigkeit | Vorhandener Code | Bedeutung für die Arbeit |
|---|---|---|
| Szenenauswahl | [StoppedVehicleAheadTrigger](../src/scene_pipeline/trigger/stopped_vehicle.py), [EpisodeManager](../src/scene_pipeline/trigger/episodes.py) | Legt fest, **welche Situationen** überhaupt im Datensatz erscheinen. |
| Objektselektion | [EgoPathAnalyzer.analyze() und build_reasons()](../src/scene_pipeline/analysis/ego_path.py) | Legt fest, **welche Objekte** Modell und JSON erhalten. |
| Metrische Geometrie | [build_context()](../src/scene_pipeline/state/sampling.py) | Koordinatentransformation, Datenfrische und Korridorüberschneidung. |
| Strukturierte Fakten | [SummaryBuilder](../src/scene_pipeline/output/summary.py), [build_sample_data()](../src/scene_pipeline/output/data.py) | Gemeinsame relevante Fakten und stabile sample-lokale IDs. |
| Visualisierung / Export | [ScenePlotter](../src/scene_pipeline/output/plots.py), [SampleWriter](../src/scene_pipeline/output/writer.py) | Dieselbe Analyse für Plots und Export; die Plots entscheiden nicht neu über Relevanz. |
| Prompts | [PromptBuilder](../src/llm_pipeline/prompting/builder.py), [Templates](../src/llm_pipeline/prompting/templates/) | Vier Varianten aus denselben Fakten, versionierten Instruktionen und Aktionsdefinitionen. |
| Inferenz | [ModelRunner](../src/llm_pipeline/inference/runner.py), [MLXSession](../src/llm_pipeline/inference/registry.py) | Modell einmal laden, alle Anfragen bearbeiten, anschließend freigeben. |
| Bewertung | [validation.py](../src/llm_pipeline/validation.py) | JSON-/Schema-Prüfung und Gegenüberstellung mit manuellen Annotationen; derzeit kein vollständiger wissenschaftlicher KPI-Benchmark. |

### 2.2 Aktuelle Selektion und ihre Bedeutung

Im [Profil `profile_02`](../src/scene_pipeline/params/profile_02.yml) stehen unter anderem:

| Teil | Aktuelle Werte |
|---|---|
| Trigger | 30° Gesamtwinkel, 1–40 m Entfernung, Geschwindigkeit ≤ 0,5 m/s, mindestens 1 s beobachteter Stillstand, mindestens ein Fahrzeug, Korridorüberschneidung erforderlich |
| Bestätigung | 5 s durchgehend erfüllte Ereignisbedingung |
| Queue | deaktiviert |
| Analyse | 100° Gesamtwinkel, 60 m Radius, 30 m Nähebereich für Klassen 1–6, Korridorhalbbreite 1,5 m, Prognosehorizont 5 s |
| Datenqualität | `max_age_s=0.5`, frisches Kamerabild standardmäßig erforderlich |

Die Objektregel lautet:

```python
relevant = geometry.valid & (
    sector | nearby | geometry.corridor_overlap | spatial | anchors
)
```

`relevance.reasons` wird von `build_reasons()` **regelbasiert erzeugt**. Diese Merkmale sind keine Ground Truth und keine LLM-Bewertungen. Die Relevanzentscheidung ist eine vorgeschaltete Heuristik; der Prognosezweig kann beispielsweise auch ein Objekt außerhalb des 60-m-Sektors auswählen. Der experimentelle Einfluss dieser Vorauswahl gehört zur Methodik.

Das System übergibt metrische Zustände und getrennte Evidenz: `distance_m` ist die horizontale Entfernung vom Ego-Referenzpunkt zum Objektmittelpunkt; `forward` und `left` sind gerichtete Koordinaten. Korridorüberschneidung beweist keine kausale Blockade. `null` bedeutet unbekannt, nicht frei. Die Standardkarte ist ein [UnknownMapProvider](../src/scene_pipeline/analysis/map_context.py); fehlende Spur-, Rechts- und Ampelzuordnungen lassen sich durch bessere Formulierungen nicht ersetzen.

### 2.3 Modelle und Promptvarianten

Die [Baseline-Konfiguration](../experiments/configs/baseline.yaml) aktiviert:

| Registry-ID | Modell im Wrapper | Konfiguration |
|---|---|---|
| `qwen35_9b` | [Qwen3.5-9B-MLX-4bit](../src/models/qwen35_9B_mlx.py) | `max_tokens=2000`, `temperature=0.2`, `enable_thinking=false` |
| `gemma4_12b` | [gemma-4-12B-it-4bit](../src/models/gemma_12B_mlx.py) | gleiche Einstellungen |

| Template | Tatsächliche Ausführung | Aktueller Knackpunkt |
|---|---|---|
| `full_json_v1` | vollständige relevante Fakten als eingerücktes JSON | lange Feldnamen, Dezimalzahlen, Metadaten und vollständiges Antwortschema |
| `compact_facts_v1` | Fakten in Textabschnitten | formatiert weiterhin nahezu alle Felder; es ist noch kein stark reduziertes Minimalformat |
| `maneuver_alternatives_v1` | nach Alternativen geordneter Kontext **plus** komplette Fakten | zusätzliche Wiederholung und längerer Input |
| `staged_assessment_v1` | ein Prompt mit drei Arbeitsanweisungen | keine drei Modellaufrufe und keine tatsächlich getrennte Reasoning-Pipeline |

Alle vier Varianten enthalten Bildinput, denselben [Systemprompt](../experiments/system_prompts/semantic_advisor_v1.md) und dasselbe [Aktionsset samt Schema](../experiments/actions/semantic_maneuvers_v1.yaml). Das ist eine sinnvolle Basis für kontrollierte Vergleiche.

**Wichtiger Implementierungsbefund:** Der als Systemprompt bezeichnete Text wird derzeit in einen einzigen `prompt.text` eingebaut. Die Wrapper übergeben diesen String an `apply_chat_template()`. In der lokal installierten Version `mlx-vlm 0.6.16` wird ein String als **User-Nachricht** behandelt (`get_message_json(..., role="user")`). Die Instruktionen sind damit vorhanden, aber nicht als separate Chat-Systemrolle transportiert. Ein Vergleich „kurzer gegen langen Systemprompt“ sollte diesen Unterschied explizit kontrollieren. Beide Modellfamilien dokumentieren rollenbasierte Chat-Templates. [Qwen-Model-Card](https://huggingface.co/Qwen/Qwen3.5-9B), [Gemma-Model-Card](https://huggingface.co/google/gemma-4-12B-it)

## 3. Vorhandene Laufzeit- und Formatbefunde

### 3.1 Kleine Bestandsaufnahme, kein neuer Benchmark

Ausgewertet wurden die **24 vorhandenen** `result.json`- und zugehörigen `validation.json`-Dateien unter [`samples/countscen1/`](../samples/countscen1/): pro Modell und Template drei Samples, jeweils eines aus `countscen1.1`, `countscen1.2` und `countscen1.3`, aus den dort gespeicherten Läufen vom 8. November 2026. Pro Zelle sind es **n=3**, nicht drei Wiederholungen derselben Szene.

| Template | Qwen 9B: Median `elapsed_s` | Schema gültig | Gemma 12B: Median `elapsed_s` | Schema gültig |
|---|---:|---:|---:|---:|
| full_json | 34,292 s | 1/3 | 56,848 s | 3/3 |
| compact_facts | 29,462 s | 1/3 | 51,529 s | 2/3 |
| maneuver_alternatives | 33,258 s | 1/3 | 55,114 s | 2/3 |
| staged_assessment | 34,391 s | 2/3 | 56,022 s | 3/3 |

Die Gesamtspanne dieser Teilmenge beträgt 28,066–58,191 s. Alle Anfragen haben Generierungsstatus `ok`; das bedeutet **nicht**, dass ihre Antworten das Schema erfüllen. Bei allen 24 Validierungen steht die Ground Truth noch auf `draft`. Eine belastbare Aussage zur fachlichen Manöverqualität ist daraus nicht ableitbar. Ein konkreter Formatfehler ist `CHECK_STOP_CAUSE` statt des erlaubten `CHECK_STOPPING_CAUSE`.

Die aktuellen Messungen umfassen gemäß `generate_one()` den Aufruf der Session einschließlich Bilddekodierung, Promptformatierung und Generierung. Nicht enthalten sind unter anderem Modellladen, Bag-Verarbeitung und nachgelagerte Validierung. Nicht separat protokolliert werden TTFT, visuelle Tokens, Prefill und Decoding. Chip, RAM, Leistungsmodus und Softwarestand der historischen Läufe sind damit nicht ausreichend als Benchmarkbedingungen dokumentiert. Die bei der Recherche installierten Versionen sind `mlx 0.32.0`, `mlx-vlm 0.6.16`, `transformers 5.14.1`; das belegt nicht den damaligen Laufzeitstand.

Für den gespeicherten Lauf von `countscen1.2` haben die Prompttexte 13.890 Zeichen (`compact_facts`), 14.804 (`maneuver_alternatives`), 15.518 (`full_json`) und 15.918 (`staged_assessment`). Der aktuelle Systemprompt allein enthält 4.618 Zeichen. **Zeichen sind keine Tokens**; für die Auswertung muss der jeweilige Modelltokenizer samt Chat- und Bildverarbeitung verwendet werden.

**Interpretation dieser Bestandsaufnahme:** Es gibt einen deutlichen Untersuchungsbedarf bei Latenz und Schemaeinhaltung. Die kleinen historischen Stichproben belegen weder ein allgemeines Modellranking noch einen kausalen Geschwindigkeitsvorteil eines Templates. Andere Outputs, Modellrevisionen, Warm-up-Effekte und Szenenbedingungen müssen kontrolliert werden.

### 3.2 Reproduzierbare Nachrechnung der Tabelle

Im Repository-Stamm ausführen; die Dateien werden nur gelesen:

```python
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

groups = defaultdict(list)
for path in Path("samples/countscen1").rglob("result.json"):
    result = json.loads(path.read_text())
    validation = json.loads((path.parent / "validation.json").read_text())
    key = (path.parent.parent.name, path.parent.name)
    groups[key].append((result["elapsed_s"], validation["output_schema_valid"]))
for key, rows in sorted(groups.items()):
    print(key, len(rows), median(row[0] for row in rows),
          sum(row[1] for row in rows))
```

## 4. Eng verwandte Arbeiten aus dem autonomen Fahren

Die Modell- und Versionsangaben beziehen sich auf die jeweils verlinkte Fassung. Ein trainierter Driving-VLM, ein Cloud-LLM mit Tools und ein unverändert lokal genutztes Instruction-VLM sind unterschiedliche Versuchsklassen.

| Arbeit / Primärquelle | Modell und Repräsentation | Beitrag und konkreter Bezug zum Projekt |
|---|---|---|
| **D1 — Jiang et al., FastDrive: [Structured Labeling Enables Faster Vision-Language Models for End-to-End Autonomous Driving](https://arxiv.org/html/2506.05442v1), 2025** | 0,9B Gesamtmodell, Qwen2.5-0.5B-Sprachkomponente; strukturierte Szenen- und Objektattribute, diskrete laterale/longitudinale Entscheidungen | Engster Bezug zu kompakten maschinenlesbaren Beschreibungen. NuScenes-S und 64/256 Bildtokens; domänenspezifisch trainiert. Der Befund ist keine Garantie, dass bloßes Kürzen eines 9B-Zero-shot-Prompts denselben Effekt erzielt. |
| **D2 — Tian et al., [DriveVLM](https://arxiv.org/html/2402.12289v3), 2024, untersuchte Fassung v3** | Qwen-VL mit 9,6B Gesamtparametern; Szenenbeschreibung, Analyse, hierarchische Planung | DriveVLM-Dual verbindet langsame Semantik mit schneller konventioneller Planung. Sehr passend zur Trennung zwischen Manöverkandidat und Ausführung. Die langsame VLM-Antwort wird durch den schnellen Zweig nicht selbst schneller. |
| **D3 — Jiang et al., [Senna](https://arxiv.org/html/2410.22313v1), 2024, v1** | Vicuna-v1.5-7B, multimodal etwa 7,1B; mehransichtige Bilder, planungsorientierte QAs und Meta-Aktionen | Trennt semantische Entscheidungen von präzisen Trajektorien. Promptinhalte werden auf Planungsrelevanz ausgerichtet. Unterstützt die eigene Entscheidung, Meterwerte aus dem Stack zu übernehmen und den VLM nicht als präzisen Geometrieplaner zu verwenden. |
| **D4 — Wen et al., [DiLu](https://openreview.net/pdf?id=OqTMUPuLuC), ICLR 2024** | GPT-3.5 für Reasoning, GPT-4 für Reflexion; textuelle Positionen, Geschwindigkeiten und Beschleunigungen aus highway-env; Retrieval-Memory | Gute Vorlage für rollen-, regel- und beispielbasierte Entscheidungsprompts. Reflexion und Memory sind zusätzliche Komponenten, nicht kostenloser Prompttext. Die Studie ist kein Nachweis schneller lokaler VLM-Inferenz. [Code](https://github.com/PJLab-ADG/DiLu) |
| **D5 — Mao et al., [A Language Agent for Autonomous Driving / Agent-Driver](https://arxiv.org/html/2311.10813v3), COLM 2024** | überwiegend `gpt-3.5-turbo-0613`; zusätzlich Llama-2-7B untersucht; numerische Wahrnehmungs-/Prädiktionsinformationen über Tools | Interessant für gezieltes Abfragen von Spur, Belegung und Konflikten statt Überladen des Prompts. Enthält Memory, Planung und Selbstreflexion. Mehrere Tool-/LLM-Schritte bringen eigene Latenz und Fehlerquellen. [Konferenzfassung](https://openreview.net/pdf?id=UPE6WYE8vg) |
| **D6 — Sima et al., [DriveLM: Driving with Graph Visual Question Answering](https://arxiv.org/html/2312.14150v3), ECCV 2024** | Baseline BLIP-2/FLAN-T5-XL; auch LLaMA-Adapter V2 7B; objektbezogene Wahrnehmungs-, Prädiktions- und Planungsfragen | Begründet einen strukturierten Zusammenhang zwischen Objekten, Interaktionen und Entscheidung. Graph-QA ist nicht gleichbedeutend mit einem langen CoT-Text. Die betrachtete Planungsevaluation ist offen; daraus folgt keine Closed-loop-Einsatzfähigkeit. [Projekt/Code](https://github.com/OpenDriveLab/DriveLM) |
| **D7 — Shao et al., [LMDrive](https://arxiv.org/html/2312.07488v2), CVPR 2024** | 7B-Backbones, unter anderem LLaVA-v1.5; Multi-Sensor-/BEV-Features und Sprachinstruktionen | Closed-loop in CARLA und LangAuto. Relevanter Beleg, dass passende visuelle und räumliche Repräsentationen entscheidend sind. Erfordert trainierte Encoder/Adapter und ist kein direkt austauschbarer Chatprompt für die vorhandene Pipeline. [Code](https://github.com/opendilab/LMDrive) |
| **D8 — Xu et al., [DriveGPT4](https://arxiv.org/html/2310.01412v3), RA-L 2024** | LLaMA-2, Video-Tokenizer und Instruction-Tuning auf BDD-X; Video, Erklärungen und Kontrollgrößen | Relevant für kurze zeitliche Bildkontexte und die Trennung von Beobachtung, Begründung und Ausgabeformat. ChatGPT dient auch der Datenerzeugung; der Modellname bedeutet nicht, dass GPT-4 den eigentlichen lokalen Fahrdecoder bildet. [Veröffentlichungsnachweis](https://hub.hku.hk/handle/10722/345944) |
| **D9 — Sha et al., [LanguageMPC](https://arxiv.org/html/2310.03026v1), 2023** | textuelle Situationsanalyse, Aufmerksamkeitszuweisung und LLM-Entscheidung mit MPC-Kopplung; exakter Checkpoint in der hier gelesenen Fassung nicht eindeutig belegt | Inhaltlich nah am semantischen Berater über einem klassischen Planner. Nützlich für die Definition einer expliziten Entscheidungsschnittstelle. Kein belastbarer lokaler Hardware- oder Geschwindigkeitsvergleich für Qwen/Gemma. |
| **D10 — Song et al., [Senna-2](https://arxiv.org/abs/2603.11219), 2026** | gemeinsame Ausrichtung von VLM-Entscheidungen und E2E-Policy mit mehrstufigem Training | Zeigt einen zusätzlichen Bewertungsbedarf: Eine richtige sprachliche Entscheidung muss nicht mit der tatsächlich erzeugten Trajektorie übereinstimmen. Für die spätere Autoware-Anbindung Entscheidung–Planer-Konsistenz separat untersuchen. |
| **D11 — Li et al., [FlashDrive](https://arxiv.org/html/2608.12932v1), 2026** | Alpamayo-1.5-10B; Streaming-KV-Wiederverwendung, spekulatives Reasoning, optimierter Flow-Aktionskopf, W4A8 und Systemoptimierungen | Sehr aktuelle Effizienzarbeit über die gesamte Inferenzkette. Die Aktionskopf-Optimierung ist für einen JSON-Berater nicht direkt anwendbar. CUDA-Ergebnisse lassen sich nicht als MLX-Geschwindigkeit übernehmen. [Projekt und Hardwaretabelle](https://z-lab.ai/projects/flashdrive/) |
| **D12 — Xie et al., [Are VLMs Ready for Autonomous Driving? / DriveBench](https://drive-bench.github.io/), CVPR 2025** | zwölf VLMs, saubere, gestörte und rein textuelle Eingaben | Untersucht, ob Antworten tatsächlich im Bild verankert sind oder aus Textmustern entstehen. Direkte Vorlage für Text-only-, Bild-only-, Bildtausch- und Störungstests. Sprachliche Plausibilität oder ein LLM-Judge allein reichen als Evaluation nicht. |

## 5. Verwandte Ansätze außerhalb des Fahrens

| Arbeit / Primärquelle | Modell / Aufgabe | Übertragbare Idee und Grenze |
|---|---|---|
| **R1 — Kim et al., [OpenVLA-OFT: Optimizing Speed and Success](https://arxiv.org/html/2502.19645v1), 2025** | OpenVLA-basierte 7B-Policy; Roboterbilder, Instruktion und optional Roboterzustand | Paralleles Decoding, Action Chunks und kontinuierliche Ausgaben statt vieler serieller Aktionstokens. Gute Begründung, nur wirklich benötigte Ausgaben zu generieren. Ein trainierter Aktionskopf lässt sich nicht durch einen kürzeren JSON-Prompt ersetzen. [Code/Projekt](https://openvla-oft.github.io/) |
| **R2 — Shukor et al., [SmolVLA](https://arxiv.org/abs/2506.01844), 2025** | 450M-VLA für Manipulation; Bilder, Sprache und Zustand | Kleines Modell, reduzierte visuelle Verarbeitung und asynchrone Ausführung auf Consumer-Hardware. Für das Projekt: Inferenz und schnelle Planner-Schleife entkoppeln. Die Beispiele können auch einen separaten Policy-Server nutzen; asynchron bedeutet nicht automatisch vollständig lokal. [Architektur und Implementierung](https://huggingface.co/blog/smolvla) |
| **R3 — Wen et al., [TinyVLA](https://arxiv.org/html/2409.12514v3), 2024; RA-L 2025** | Pythia-basierte kompakte VLM-Familie mit Diffusionsdecoder für Roboteraktionen | Kleine spezialisierte Modelle können nützlicher sein als große allgemeine Decoder. Im Paper reicht die beschriebene VLM-Familie von 40M bis 1,4B; „TinyVLA“ ist daher kein einzelner fest definierter 100M-Checkpoint. [Projekt](https://tiny-vla.github.io/) |
| **R4 — Pertsch et al., [FAST: Efficient Action Tokenization](https://arxiv.org/abs/2501.09747), 2025** | kompakte Tokenisierung zeitlicher Roboteraktionssequenzen | Ausgaberepräsentation ist ein eigener Effizienzhebel. FAST bezeichnet hier einen Aktions-Tokenizer und ist weder FastDrive noch eine Methode zur Kompression beliebiger Szene-JSONs. [Autorenprojekt](https://www.pi.website/research/fast) |
| **R5 — Ahn et al., [SayCan](https://say-can.github.io/), 2022** | PaLM-basierte Sprachplanung mit separat gelernten Ausführbarkeitswerten für Roboterskills | Ein sprachlich plausibler Vorschlag wird mit externer Ausführbarkeit gekoppelt. Analogie: LLM schlägt Manöver vor; Planner prüft Geometrie, Recht und Dynamik. Kein kleines lokales VLM und kein Fahrbenchmark. |
| **R6 — Lin et al., [ShowUI](https://arxiv.org/abs/2411.17465), 2024/2025** | 2B-VLA für GUI-Screenshots und diskrete Interaktionen | Zeigt Bild → kompakter Zustand/Aktionsraum auch außerhalb der Robotik. Visuelle Tokenselektion und kuratierte Daten helfen bei einem eng definierten Problem. Gute methodische Analogie; keine Evidenz für die Qualität von Fahrentscheidungen. [Modell](https://huggingface.co/showlab/ShowUI-2B) |

## 6. Arbeiten zu Grounding, Promptlänge und effizienter Inferenz

| Quelle | Was sie tatsächlich untersucht | Konsequenz für dieses Projekt |
|---|---|---|
| **P1 — Yang et al., [Set-of-Mark Prompting](https://arxiv.org/abs/2310.11441), 2023** | Markierungen auf Bildern als referenzierbare visuelle Regionen, insbesondere mit GPT-4V | Eine später verifizierte Projektion von Track-IDs ins Bild könnte die Verbindung zwischen `O2` und visuellen Eigenschaften verbessern. Beliebige Bildnummern ohne Tracking-/Kalibrierungsbezug sind keine zuverlässige Zuordnung. |
| **P2 — Yan et al., [List Items One by One](https://openreview.net/pdf?id=UfWwBaLuXV), COLM 2024** | Offene MLLMs verstehen SoM-Markierungen nicht automatisch; gezielte Daten und Training sollen dies verbessern | Wichtiges Gegenbeispiel: Verbesserungen von GPT-4V mit Markierungen nicht ungeprüft auf ein kleines lokales VLM übertragen. Das Verständnis der Markierungen separat testen. |
| **P3 — Vasu et al., [FastVLM](https://machinelearning.apple.com/research/fastvlm-efficient-vision-encoding), CVPR 2025** | schneller Vision-Encoder mit weniger Bildtokens; Effizienz über die ganze visuelle Eingabeverarbeitung | Sehr passender zusätzlicher Modellkandidat. Offizielle 0,5B-, 1,5B- und 7B-Versionen sowie Export-/App-Unterstützung für Apple-Geräte. Die Architektur muss als eigener Backendkandidat integriert und auf den konkreten Szenen geprüft werden. [Offizieller Code](https://github.com/apple-aiml-research/ml-fastvlm) |
| **P4 — Chen et al., [FastV](https://arxiv.org/abs/2403.06764), ECCV 2024** | Reduktion visueller Tokens in tieferen VLM-Schichten | Bildtokens können erheblichen Aufwand verursachen. FLOP-Reduktion ist nicht identisch mit End-to-End-Latenzgewinn; Implementierung, Modellarchitektur und Hardware zählen mit. Kein direkt eingebauter Schalter in den vorhandenen Wrappern. |
| **P5 — Yang et al., [EfficientVLA](https://arxiv.org/abs/2506.10100), 2025** | Layer-Pruning, visuelle Tokenselektion und Caching im Diffusionsaktionskopf | Zusammenhängende Profilierung ist sinnvoller als ausschließlich Text zu kürzen. Die veröffentlichte CogACT-Beschleunigung betrifft einen anderen Aufgaben- und Backendtyp; nur passende Teilideen sind übertragbar. |
| **P6 — Lin et al., [AWQ und TinyChat](https://arxiv.org/abs/2306.00978), MLSys 2024** | aktivierungsbewusste Gewichtsquantisierung und hardwareangepasste Inferenz | Liefert die wissenschaftliche Grundlage für lokale Low-bit-Ausführung. Ein Dateiname mit `4bit` beweist aber keine AWQ-Quantisierung; im Projekt werden MLX-Community-Konvertierungen verwendet. Präzision, Konvertierung und Runtime getrennt dokumentieren. |
| **P7 — Pan et al., [LLMLingua-2](https://arxiv.org/abs/2403.12968), Findings ACL 2024** | trainierte extraktive Promptkompression | Relevante Vergleichsidee für lange Beschreibungen. Zusätzlicher Kompressor kostet selbst Rechenzeit. Bei metrischen Szenendaten dürfen Einheiten, Vorzeichen, Negationen und Unbekanntheitsmarker nicht unkontrolliert entfallen. Zuerst deterministische Feldselektion testen. |
| **P8 — Liu et al., [Lost in the Middle](https://arxiv.org/abs/2307.03172), 2023/2024** | positionsabhängige Nutzung von Informationen in langen Kontexten | Motiviert Tests der Reihenfolge wichtiger Fakten. Es beweist nicht, dass die heutigen Qwen-/Gemma-Modelle in Fahrszenen denselben Effekt haben; das ist eine eigene Hypothese. |

## 7. Was veröffentlichte Geschwindigkeiten wirklich bedeuten

Diese Werte sind **innerhalb der jeweiligen Studie** aussagekräftig. Sie sind wegen unterschiedlicher Hardware, Aufgaben, Trainingsverfahren und Ausgabelängen nicht als gemeinsame Bestenliste zu lesen.

| System / Quelle | Veröffentlichte Messung | Einschränkung für die Übertragung |
|---|---|---|
| [DriveVLM-Dual v3, Tabelle 4](https://arxiv.org/html/2402.12289v3) | Orin: 1,5 s pro Szene für DriveVLM, 0,3 s für traditionellen Zweig beziehungsweise Dual-System | Der schnelle Pfad bestimmt die Planner-Frequenz; die neue semantische Auswertung braucht weiterhin länger. |
| [Senna v1, Laufzeittabelle](https://arxiv.org/html/2410.22313v1) | Senna-32: sechs Bilder, 424 Prompttokens, elf Outputtokens, 0,35 s **Decode Latency** | Kein vollständiger Sensor-bis-Entscheidung-Wert. Nicht mit den 30–60 s für einen langen lokalen JSON-Output gleichsetzen. |
| [FastDrive, Tabelle IV](https://arxiv.org/html/2506.05442v1) | 4,85 FPS auf NuScenes-S für FastDrive-64; 2,86 FPS auf DriveLM für dieselbe Modellvariante | Aufgaben-/Datensatzbedingungen unterscheiden sich. Die Versuchssektion nennt acht RTX 4090; die hier gelesene Stelle klärt den Inferenz-Parallelisierungsgrad nicht ausreichend für einen Single-GPU-Vergleich. |
| [OpenVLA-OFT, Tabelle II](https://arxiv.org/html/2502.19645v1) | A100, 100 Anfragen: OpenVLA 0,240 s / 4,2 Aktionen/s; PD+AC+Cont-L1 0,073 s / 109,7 Aktionen/s bei acht Aktionen pro Chunk | 109,7 Aktionen/s sind **nicht** 109,7 unabhängige Wahrnehmungsentscheidungen/s. Die kürzere Latenz entsteht auch durch einen trainierten anderen Decoder. |
| [TinyVLA, Abbildung 1](https://arxiv.org/html/2409.12514v3) | relativer Latenzvergleich gegen OpenVLA auf derselben A6000 | Aussage für Manipulation und konkrete Modellvarianten; keine Apple-Silicon- oder Fahrmessung. |
| [FlashDrive, Hardwaretabelle](https://z-lab.ai/projects/flashdrive/) | Alpamayo-1.5-10B, eine Trajektorie: RTX PRO 6000 716,9 → 151,4 ms; Jetson Thor 3770,3 → 943,6 ms | Selbst dieselbe Methode variiert stark mit der Hardware. Mehrere kombinierte Optimierungen und trainierte Komponenten; kein Prompt-only-Gewinn. |

**Für das Paper getrennt berichten:** Zeit bis zum ersten Token, Zeit bis zur vollständigen validen Entscheidung, Aktionen pro Chunk, Controller-Frequenz, VLM-Aufruffrequenz und End-to-End-Alter der verwendeten Beobachtung.

## 8. Wie die Situation dem LLM präzise erklärt werden sollte

Die folgenden Punkte sind **Vorschläge für eigene Experimente**, keine schon nachgewiesenen Verbesserungen dieses Projekts.

### 8.1 Drei getrennte Informationsebenen

| Ebene | Geeigneter Inhalt | Was daraus nicht automatisch folgt |
|---|---|---|
| Messung | Objektklasse, ID, Position, Ground Speed, gemessene Stillstandsdauer, Zeitstempel | Fahrabsicht, Spurzugehörigkeit oder Rechtslage |
| Abgeleitete Geometrie | Korridorüberschneidung, Prognose nahe Korridor, mögliche zeitgleiche Überlappung | sichere Kollision, kausale Blockade oder garantierte Freigabe |
| Visueller Kontext | erkennbare Baustelle, Warnblinkerhinweis, Personen, ungewöhnliche Ladung | Zuordnung zu einer Track-ID ohne verifizierte Projektion; Blinkzustand aus nur einem Frame |

Die Messwerte sollte der Stack bereitstellen. Das VLM sollte zusätzliche semantische Hinweise bewerten und die diskreten Optionen vergleichen. Die hybrid arbeitenden Systeme in Abschnitt 4 sind dafür wesentlich näherliegende Vergleiche als reine bildbasierte Chatbots.

### 8.2 Drei Eingabeformate bei identischem Informationsgehalt vergleichen

**A — lesbarer Kurztext:**

```text
O1 car: 9.1 m away, 0.4 m ahead, 9.1 m right; stationary, 0.05 m/s.
```

**B — kompakte benannte Felder:**

```text
Units: m, m/s. x=forward, y=left, d=XY center distance, v=ground speed; ?=unknown.
O1 car: x=+0.4 y=-9.1 d=9.1 v=0.05 stationary corridor=false conflict=?
```

**C — Tabelle mit einmaliger Kopfzeile:**

```text
id type x_m y_m d_m v_mps corridor conflict
O1 car +0.4 -9.1 9.1 0.05 false ?
```

Dabei gilt:

- Den Inhalt konstant halten. Eine Tabelle mit zwei Feldern ist kein sauberer Formatvergleich zu JSON mit zehn entscheidungsrelevanten Feldern.
- **Tokenizer statt Wortzahl messen.** Weniger Zeichen müssen nicht proportional weniger Tokens bedeuten; auch die Legende zählt mit.
- Unbekannte Werte und fehlende Geometrie explizit erhalten. Eine weggefilterte Beobachtung darf nicht als freie Fläche erscheinen.
- `d` ist aus `x,y` redundant, kann aber die Interpretation erleichtern. Deshalb `x,y` gegen `x,y,d` als eigene Ablation prüfen.
- Werte nur für den Prompt runden; volle Präzision für Analyse und Planner bewahren. Kategorien vor dem Runden berechnen und Fälle unmittelbar an Schwellen testen.
- Relevanzgründe als abgeleitete Merkmale kennzeichnen. `trigger_anchor` könnte sonst als besonders „wichtig“ interpretiert werden, obwohl lediglich die Auswahlhistorie beschrieben wird.
- Den bloßen Abstand nicht mit zeitlichem Konflikt gleichsetzen. Ein schnell wegfahrendes Objekt und ein langsam querendes Objekt können trotz ähnlicher Entfernung völlig andere Relevanz besitzen.

Die formalen kurzen Objektattribute in FastDrive und die objektbezogenen Beziehungen in DriveLM motivieren diesen Versuchsaufbau; sie bestimmen noch nicht, welches Format für die vorhandenen Modelle gewinnt. [FastDrive](https://arxiv.org/html/2506.05442v1), [DriveLM](https://arxiv.org/html/2312.14150v3)

### 8.3 `slow`, `medium`, `fast` als Versuchsvariable

Diese Wörter vermischen leicht Geschwindigkeit und Gefährdung. Für die Studie sind drei Varianten sinnvoll: **nur Zahlen**, **nur Kategorien**, **Zahlen plus Kategorien**. Die Klassengrenzen müssen vorab festgelegt und über alle Modelle gleich bleiben. Die diskutierten Grenzen von 10 und 50 m/s entsprechen 36 und 180 km/h; damit würde ein Fahrzeug mit 100 km/h noch als `medium` erscheinen.

Ein präziser kurzer Bedeutungsvertrag könnte lauten:

```text
Speed labels describe motion, not safety. Use position, direction and predicted conflict together.
Stationary objects may block the path. A missing conflict estimate does not mean clear.
Do not recommend entering a known conflicting area. Candidate maneuvers still require planner checks.
```

Falls „fast“ zusätzlich eine erhöhte Aufmerksamkeit auslösen soll, ist das eine **eingebrachte Entscheidungsheuristik**. Sie sollte separat von den neutralen Zustandsdaten untersucht werden. Sonst lässt sich schwer unterscheiden, ob das Modell die Szene interpretiert oder die bereits sprachlich vorgegebene Empfehlung nachspricht.

### 8.4 Bild und Objektdaten eindeutig verbinden

Aktuell verbietet der Systemprompt zu Recht, visuelle Eigenschaften ohne verifizierte Projektion einer konkreten ID zuzuordnen. Für eine Erweiterung wären kalibrierte, zeitlich passende ID-Markierungen im Kamerabild ein Experiment. Die Metadaten müssen auch nicht sichtbare und verdeckte Objekte unterscheiden. [SoM](https://arxiv.org/abs/2310.11441) liefert dafür eine Ausgangsidee; [List Items One by One](https://openreview.net/pdf?id=UfWwBaLuXV) zeigt, warum kleine offene VLMs solche Marker nicht automatisch zuverlässig verstehen.

Bildauflösung und Objekt-Crops getrennt vergleichen: ein günstiger globaler Frame, ein höher aufgelöster Frame oder globaler Frame plus ein begründeter Crop. Mehr Crops erhöhen unter Umständen die visuellen Tokens und entfernen räumlichen Kontext. Bei Kamerabildern müssen außerdem Szene, Zeitpunkt, Sichtfeld und Beschränkung auf die Frontansicht im Input erkennbar sein.

## 9. Aufbau eines kurzen Systemprompts

### 9.1 Sinnvolle Bestandteile

| Bestandteil | Zweck |
|---|---|
| Rolle und Verantwortungsgrenze | semantischen Kandidaten empfehlen; Planner prüft Ausführbarkeit |
| Eingabevertrag | Koordinaten, Einheiten, Zeitbezug, Ground Speed, Bedeutung von `null` |
| Evidenzgrenzen | Bild kann Bedeutung ergänzen; keine erfundene ID-Zuordnung, Rückraumfreigabe oder zeitliche Aktivität |
| Entscheidungsraum | einmalige Definition der erlaubten Empfehlungen und Interpretation von `ABSTAIN` |
| Prioritäten | bekannte Konflikte berücksichtigen; fehlende Information nicht in Freigabe oder pauschales Veto umdeuten |
| Ausgabevertrag | schema-konformes Ergebnis mit vorhandenen IDs und knapper Begründung |

**Systemrolle und Szeneninhalt trennen.** Für das Experiment sollte ein echter `system`-Nachrichtenblock gegen die derzeitige String-Konkatenation getestet werden. Ein statischer Rollenblock erleichtert zugleich die Kontrolle eines wiederverwendbaren Präfixes. Die tatsächliche Umsetzung muss an das jeweilige Chat-Template angepasst werden. [Qwen](https://huggingface.co/Qwen/Qwen3.5-9B), [Gemma](https://huggingface.co/google/gemma-4-12B-it)

### 9.2 Vorschlag für eine kompakte Instruktionsvariante

**Experimententwurf, noch kein Ersatz für den vorhandenen Systemprompt:** Das vollständige aktuelle Aktionsset und Antwortschema bleiben separate, versionierte Bestandteile. Die Abkürzung darf die Semantik der bisherigen Regeln nicht stillschweigend verändern.

```text
You recommend a semantic maneuver candidate for Autoware. You do not authorize execution.
The planner checks legality, gaps, predicted conflicts and trajectory feasibility.

Use only supplied facts and object IDs. null means unknown, not false or clear.
Coordinates are ego-relative: x forward, y left; distances are XY center distances.
Speeds are ground speeds. Observed stationary durations are lower bounds.
Corridor overlap does not establish stopping cause or an unavoidable blockage.

The front image adds visible scene cues. Without verified projection, do not attach
image cues to object IDs. One image cannot establish rear clearance or flashing lights.
Report material contradictions. Missing image evidence is not evidence of absence.

Distinguish ordinary traffic waiting from a local obstruction. Consider reported legal
lane alternatives as candidates. Do not bypass ordinary waiting solely to make progress.
Known conflicts matter; missing execution checks remain required_checks.
Missing map data do not cancel explicitly supplied lane facts. Do not invent facts.
Use ABSTAIN when essential decision evidence is insufficient.

Return only the supplied JSON schema, with supported enum values and a short explanation.
```

Few-shot-Beispiele anschließend als **separate Ablation** testen: keine Beispiele versus ein bis drei gezielt kontrastierende Fälle mit gleicher Geometrie, aber unterschiedlicher Ursache. Beispiele aus der Trainings-/Entwicklungsmenge nehmen und szenengruppenweise von der Testmenge trennen. DiLu ist eine Vorlage für erfahrungsbasierte Kontexte, nicht der Beweis, dass zusätzliche Beispiele hier immer helfen. [DiLu](https://openreview.net/pdf?id=OqTMUPuLuC)

Die drei Bewertungsstufen aus dem aktuellen `staged_assessment` können als kurze Arbeitsanweisung erhalten bleiben. Einen langen sichtbaren Reasoning-Text sollte die Produktionsausgabe nicht verlangen. Ein Experiment „Thinking an/aus“ ist davon getrennt: Es betrifft das Modell-Template und gegebenenfalls intern generierte Tokens, nicht nur die Worte „think step by step“ im Prompt.

### 9.3 Ausgabe gezielt begrenzen

Das aktuelle Schema enthält sieben Pflichtfelder und lange Enum-Bezeichner. Ein kleiner Fehler wie `CHECK_STOP_CAUSE` macht die Antwort ungültig. Die einfachsten Untersuchungen sind:

1. Aktuelles Schema mit nachgelagerter Prüfung als Referenz beibehalten.
2. Dasselbe Schema mit **schema-/grammatikbeschränktem Decoding** testen. Das sichert die Form und erlaubten Werte, nicht die fachliche Richtigkeit.
3. Ein neues, separat versioniertes Online-Schema mit Empfehlung, Objekt-IDs und ausstehenden Checks gegen die ausführliche Diagnoseausgabe vergleichen.
4. Tatsächliche Outputtokens messen. `max_tokens=2000` ist nur eine Obergrenze; ein kleineres Limit beschleunigt eine ohnehin früh beendete Antwort nicht automatisch. Zu kleine Limits erzeugen abgeschnittenes JSON.

Die aktuelle MLX-VLM-Dokumentation beschreibt strukturierte Ausgaben im Server. Die vorhandenen Wrapper nutzen bisher direkt `stream_generate()` ohne diese Übergabe. Unterstützung im gewählten API-Pfad und in der installierten Version muss daher erst geprüft werden. [MLX-VLM: strukturierte Ausgabe und Inferenzfunktionen](https://github.com/Neywa-Labs/mlx-vlm)

## 10. Inferenzzeit verringern: eine messbare Reihenfolge

### 10.1 Erst die Zeit zerlegen

Für einen einzelnen Durchlauf sind mindestens diese Zeiten zu unterscheiden:

```text
T_end_to_end = T_read/extract + T_select + T_image/process + T_prefill
             + T_decode + T_validate + T_transport
T_cold      = T_model_load + T_end_to_end
observation_age_at_decision = decision_available_time - observation_capture_time
```

Die konkrete Pipeline hat keinen Flow-Matching-Aktionskopf. Optimierungen dieses Teils fremder VLA-Systeme fallen hier weg. Dafür sind die Länge der Modellantwort, Bildtokens und Prompt-Prefill direkt relevant. Bei serieller Generierung kann man den Decodinganteil grob als Outputtokens geteilt durch gemessene Tokens/s betrachten; das ist eine Messhilfe, keine konstante Hardwaregarantie.

| Priorität | Maßnahme | Stand im Projekt / notwendiger Nachweis |
|---|---|---|
| 1 | pro Anfrage Texttokens, Bildtokens/Pixelbudget, Outputtokens, TTFT und Gesamtzeit erfassen | bisher hauptsächlich `elapsed_s`; MLX-Streaming-Metadaten werden in den Wrappern auf `chunk.text` reduziert |
| 2 | Modell resident halten und Warm-up kontrollieren | einmaliges Laden pro Modelllauf ist bereits implementiert; kein noch ungenutzter Hauptgewinn |
| 3 | schema-konforme kurze Ausgabe, begrenzte Erklärung | mit 128/256/512 Outputtokenbudgets experimentieren; Trunkierung und Fehler mitzählen |
| 4 | kompaktes Faktentemplate plus kurze statische Instruktion | aktuelle Textvariante ist noch relativ lang; Schema und Instruktionsblock machen ebenfalls Aufwand |
| 5 | Bildauflösung / Bildtokenbudget variieren | bisher kein explizites Budget in `ModelConfig`; Backend und Processor verwenden ihre Voreinstellungen |
| 6 | kleinere VLMs mit identischem Aufgabenvertrag | zunächst 4B statt 9B/12B testen, dann kleinere spezialisierte Modelle |
| 7 | identische Präfixe und Bildfeatures wiederverwenden | nur bei tatsächlich identischen Inputs; das beschleunigt Wiederholungen, nicht automatisch neue Szenen |
| 8 | asynchrone, ereignisbasierte semantische Auswertung | Laufzeitarchitektur für die spätere Live-Anbindung, nicht durch die Offline-Sampling-Frequenz schon umgesetzt |
| 9 | weitere Quantisierung, spekulatives Decoding oder Architekturänderungen | erst nach Profilierung; Akzeptanzrate, Zusatzspeicher, Backendunterstützung und Qualitätsverlust messen |

**Bildbudget ist modellspezifisch:** Gemma dokumentiert variable Bildtokenbudgets von 70 bis 1120 und nennt niedrige Budgets unter anderem für Klassifikation und Videoverständnis. Der Projekt-Wrapper bietet diese Wahl noch nicht an. Gemma- und Qwen-Processorparameter sind nicht einfach austauschbar. [Gemma-Model-Card](https://huggingface.co/google/gemma-4-12B-it)

**Caching kontrollieren:** MLX-VLM beschreibt wiederverwendbare Bildfeatures, Präfix-/Cachefunktionen und spekulatives Decoding. Daraus folgt nicht, dass die direkten `stream_generate()`-Aufrufe im Repository diese bereits verwenden. Für vier Templates derselben Szene kann eine wiederverwendete Bildkodierung nützlich sein; ein fairer Bericht weist Cache-Hit und Cache-Miss separat aus. Wechselnde Szenen benötigen neue visuelle Evidenz. [MLX-VLM-Dokumentation](https://github.com/Neywa-Labs/mlx-vlm)

**Asynchron ist kein Ersatz für Aktualität:** Für eine spätere Live-Schleife nur den neuesten relevanten Zustand zur Inferenz vormerken, alte Warteschlangeneinträge verwerfen und veraltete Empfehlungen nicht übernehmen. Der schnelle Planner arbeitet weiter. SmolVLA liefert dafür ein methodisches Vorbild, aber das bloße Überlappen von Ausführung und Inferenz verkürzt nicht die Dauer einer einzelnen Modellantwort. [SmolVLA](https://huggingface.co/blog/smolvla)

## 11. Modellwahl für die nächsten Experimente

Die Empfehlung ist eine **gestufte Kandidatenliste**, kein aus allgemeinen Benchmarks abgeleitetes Qualitätsranking für diese Fahrdaten.

| Kandidat | Rolle im Versuch | Begründung und Grenze |
|---|---|---|
| [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) | vorhandene Referenz | bereits integrierte 4-bit-Version; aktuelle Szenen-/Schemafehler gesondert messen |
| [Gemma 4 12B](https://huggingface.co/google/gemma-4-12B-it) | vorhandene größere Gegenprobe | vorhandene Integration; eigene Bildverarbeitung und Thinking-Semantik, daher nicht nur über Parameterzahl vergleichen |
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) | erster zusätzlicher Kandidat | gleiche Familie, kleineres VLM; systematisch gegen 9B testen statt Prompt und Modell gleichzeitig zu ändern |
| [Gemma 4 E4B](https://huggingface.co/google/gemma-4-E4B-it) | kleine zweite Modellfamilie | multimodal und für lokale Einsatzbereiche interessant; E-Bezeichnung nicht ungeprüft als gleiche Architektur/Parameterzählung wie ein dichtes 4B-Modell behandeln |
| [SmolVLM2-2.2B](https://huggingface.co/HuggingFaceTB/SmolVLM2-2.2B-Instruct) | kleine generische Kontrollbedingung | Bild-/Video-VLM; testet, ob kuratierte strukturierte Fakten einen kleineren semantischen Decoder ausreichend unterstützen |
| [FastVLM 0.5B / 1.5B](https://github.com/apple-aiml-research/ml-fastvlm) | Effizienz-Gegenprobe auf Apple-Hardware | offizieller Apple-Silicon-Export vorhanden; anderer Integrationspfad und unbewiesene Driving-Qualität |
| FastDrive / Senna / Alpamayo-artige Driving-Modelle | Literatur- und spätere Trainingsbaselines | andere Aktionsräume, Eingabeverträge und Training; keine unmittelbar austauschbaren Modell-IDs für die vorhandene Registry |

Als Alternative zum MLX-Backend unterstützt `llama.cpp` multimodale Eingaben über `libmtmd` und entsprechende Server-/CLI-Werkzeuge. Ob die konkrete Modellrevision und ihre Quantisierung vollständig unterstützt werden, muss separat geprüft werden. Ein Backendvergleich sollte dieselben Gewichtsversionen, Bildbedingungen und Ausgaben verwenden. [Offizielle multimodale Dokumentation](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md)

### Thinking und Sampling

Qwen3.5 dokumentiert explizite Thinking-/Non-Thinking-Konfigurationen; ältere textuelle Schalter wie `/think` sind kein allgemeiner Ersatz dafür. Gemma hat eigene Steuer- und Kanalmarker. `enable_thinking=false` ist deshalb ein guter kontrollierter Ausgangspunkt, muss aber im tatsächlich erzeugten Chat-Template und Output überprüft werden. [Qwen-Dokumentation](https://huggingface.co/Qwen/Qwen3.5-9B), [Gemma-Dokumentation](https://huggingface.co/google/gemma-4-12B-it)

Die aktuelle Temperatur 0,2 ist eine Versuchseinstellung. Sie ist weder eine Sicherheitsgarantie noch für alle Modelle die veröffentlichte Standardeinstellung. Für den Modellvergleich entweder bewusst einheitliche Bedingungen verwenden oder herstellerspezifische Einstellungen als eigene Vergleichsbedingung berichten. Seeds und Wiederholungen protokollieren; bei stochastischer Generierung keine Schlussfolgerung aus einer einzelnen Antwort ziehen.

### Quantisierung und Speicher

Vier-Bit-Gewichte reduzieren den Speicherbedarf; der Gesamtspeicher enthält aber zusätzlich nicht quantisierte Komponenten, Aktivierungen, Bildfeatures und Caches. Deshalb sind „9B × 4 Bit“ oder „12B × 4 Bit“ keine vollständigen RAM-Angaben. Den tatsächlichen Peak-Memory messen. Nicht davon ausgehen, dass kleinere Gewichte jede Phase gleich stark beschleunigen. [AWQ/TinyChat](https://arxiv.org/abs/2306.00978)

Für das Paper festhalten: vollständige Modell-ID und Revision, Quantisierungsverfahren/-bits, Processorrevision, Runtimeversion, Chip/GPU, RAM/VRAM, Threading beziehungsweise GPU-Offload, Leistungsmodus, Bildbudget und generierte Tokenzahl.

## 12. Konkreter Versuchsplan für eine wissenschaftliche Auswertung

### 12.1 Forschungsfragen und Hypothesen

| Frage | Prüffähige Hypothese | Minimale Gegenprobe |
|---|---|---|
| Wie soll die Situation codiert werden? | kompakte benannte Objektattribute senken Tokens und Latenz ohne relevanten Qualitätsverlust | JSON, Kurztext und Tabelle mit identischen Fakten |
| Hilft das Kamerabild? | das Bild verbessert die Unterscheidung lokaler Blockade und gewöhnlichen Wartens | identische Fälle mit Text-only und Text+Bild; zusätzliche Bild-only-Kontrolle |
| Wie groß muss das Modell sein? | die strukturierte Vorverarbeitung ermöglicht einen kleineren Decoder | 4B gegen 9B; danach zweite Familie und kleineres VLM |
| Helfen Geschwindigkeitskategorien? | Kategorien erleichtern die Interpretation, ohne riskante Schlussfolgerungen zu erhöhen | Zahlen, Klassen, beides; explizite Gegenfälle „langsam aber konfliktträchtig“ |
| Wie viel Instruktion ist nötig? | kurzer, echter Systemrollenblock erhält wichtige Evidenzregeln | bisheriger Stringprompt versus Rollenaufteilung; danach Lang-/Kurzfassung |
| Wie kurz kann der Output sein? | kompaktes Schema reduziert vollständige Entscheidungszeit | aktuelles Schema versus versionierte Kurzfassung bei gleicher Entscheidungsaufgabe |
| Ist die Erklärung bildgestützt? | relevante Bildänderungen verändern die Empfehlung angemessen | korrektes Bild, Bildtausch, Verdeckung, fehlendes Bild |

### 12.2 Daten und Bewertung

- **Szenengruppenweise trennen:** zeitlich benachbarte Samples derselben Fahrt oder Varianten derselben Blockadesituation gehören nicht zufällig auf Training und Test verteilt. `countscen1.1`–`.3` sind keine ausreichend große unabhängige Benchmarkbasis.
- **Ground Truth vervollständigen:** erwartete Interpretation, begründete akzeptable Empfehlung(en), entscheidende Objekt-IDs, unbekannte Fakten und unzulässige Schlussfolgerungen annotieren. Mehrere fachlich vertretbare Manöverkandidaten können möglich sein; die derzeitige Einzelfeld-Gegenüberstellung bildet das nur begrenzt ab.
- **Verweigerung separat bewerten:** `ABSTAIN` kann bei fehlender essenzieller Evidenz richtig sein; pauschales Warten oder Verweigern darf aber nicht alle Fortschrittsfälle scheinbar sicher lösen.
- **Evidenztreue prüfen:** erfundene Spurfreigaben, Ampelzustände, Bild-ID-Zuordnungen und Konfliktfreiheit bei `null` als eigene Fehlerklassen erfassen.
- **Format und Inhalt trennen:** JSON parsebar, Schema gültig, zulässige IDs, fachlich akzeptable Empfehlung und zeitlich noch gültige Empfehlung sind verschiedene Kriterien.
- **Baseline ohne LLM:** einfache, offen dokumentierte Regeln beziehungsweise ein kleiner klassischer Klassifikator auf denselben strukturierten Merkmalen. Nur so ist sichtbar, was das VLM zusätzlich leistet.

DriveBench begründet insbesondere, warum der visuelle Nutzen und die Reaktion auf fehlende oder gestörte Bilder separat untersucht werden sollten. Seine Ergebnisse sind nicht automatisch die Ergebnisse dieses eigenen Datensatzes. [DriveBench](https://drive-bench.github.io/)

### 12.3 Metriken und Benchmarkprotokoll

| Kategorie | Mindestens berichten |
|---|---|
| Qualität | Interpretation und akzeptable Empfehlung, Macro-F1 bei festem Labelvertrag, gefährliche Fehlvorschläge, unnötiges Warten/Abstain, Evidenzfehler |
| Format | Parse-/Schema-Gültigkeit, unbekannte IDs, Trunkierung, Zahl erforderlicher Retries |
| Zeit | Laden, Warm-up, TTFT, vollständige Antwort, Validierung, End-to-End, p50/p95/p99 bei hinreichendem n |
| Ressourcen | Text-/Bild-/Outputtokens, Bildauflösung und Crops, Peak-Memory, Energie nur bei tatsächlich vorhandener Messung |
| Aktualität | Alter des Zustands bei Antwortverfügbarkeit; Anteil veralteter oder verworfener Empfehlungen |

Bei nur drei Beobachtungen keine belastbare p99-Aussage behaupten. Für Wiederholungen denselben Szeneneingang verwenden, Modell resident halten, Reihenfolge randomisieren, warme und kalte Fälle trennen und alle Fehlversuche mitzählen. Konfidenzintervalle beziehungsweise Unsicherheit berichten. Niedrigere Zeit durch häufig abgebrochene Antworten ist kein Inferenzerfolg.

Eine Ziel-Latenz vorab aus dem Einsatzmodus ableiten. Eine selten aufgerufene semantische Neuinterpretation einer stehenden Szene hat einen anderen Vertrag als ein 10-Hz-Regelkreis. Auch dort muss jedoch ein für 30 s altes Bild erzeugter Vorschlag bei späterer Ausführung gegen den aktuellen Zustand überprüft werden. Der Prognosehorizont von 5 s ist kein Nachweis, dass eine 30-s-Inferenz noch aktuelle Konfliktinformation liefert.

### 12.4 Empfohlene Reihenfolge

1. Die drei bereits vorhandenen Testfälle manuell annotieren und Schemafehler verstehen; daraus noch keine Generalisierung behaupten.
2. Instrumentierung und echte Nachrichtenrollen ergänzen; danach eine unveränderte Referenz neu messen.
3. Ein kompaktes Faktentemplate mit gleichen Informationen und kontrollierter Ausgabe erstellen.
4. Text-only gegen Text+Bild mit mehreren Bildbudgets testen.
5. Qwen 4B gegen Qwen 9B vergleichen; erst danach weitere Modellfamilien aufnehmen.
6. Promptregeln, Beispiele, Geschwindigkeitsklassen und Objektselektion jeweils einzeln ablatieren.
7. Mit größerem, unabhängigen Szenensatz Qualität–Latenz–Speicher-Paretofront bestimmen.
8. Eine spätere Live-Integration mit asynchronem Berater, Aktualitätsgrenze und Planner-Prüfung gesondert evaluieren.

Das ist ein sequenzieller Versuchsplan. Ein vollständiges Kreuzprodukt aus allen Modellen, Auflösungen, Prompts, Thinking-Modi und Schemas würde früh viel Rechenzeit verbrauchen und die Fehleranalyse erschweren.

## 13. Einordnung und möglicher Beitrag des Papers

Ein belastbarer Beitrag wäre eine **kontrollierte Untersuchung lokaler multimodaler Manöverberatung aus realen ROS-Aufzeichnungen**: vorverarbeitete metrische Fakten, explizite unbekannte Zustände, begrenzter Aktionsraum, mehrere Promptrepräsentationen und ein dokumentierter Qualitäts-/Latenzvergleich kleiner Modelle.

Nicht als Neuheit beanspruchen: „LLMs für autonome Fahrzeuge“, „Bild plus Text für Entscheidungen“ oder „High-level-LLM mit klassischem Planner“. Die verwandten Arbeiten decken diese Grundideen bereits ab. Interessant ist die konkrete Evidenz, **welche Information ein kleiner lokaler VLM wirklich benötigt, wie kurz sie codiert werden darf und ob der Bildnutzen die zusätzliche Laufzeit rechtfertigt**.

Ein möglicher englischer Arbeitstitel:

> Efficient Local Vision–Language Models for Semantic Maneuver Recommendation from Structured Driving Scenes

Die entscheidenden derzeitigen Knackpunkte sind damit:

| Thema | Ist-Zustand | Nächster belastbarer Nachweis |
|---|---|---|
| **Prompttemplate** | vier reproduzierbare Varianten, aber lange gemeinsame Instruktionen/Schema und noch keine echte Systemrollen-Trennung | kleineres Format bei gleichem Faktengehalt; Umgang mit unbekannten Werten und IDs erhalten |
| **Inferenzzeit** | historische Teilmenge etwa 28–58 s; nur grobe Gesamtdauer erfasst | Phasenprofil, reale Tokenzahlen, Bildbudget, kurze valide Antwort, genügend Wiederholungen |
| **Modellauswahl** | zwei 4-bit-VLMs mit 9B/12B; keine abschließende semantische Bewertung | kleinere Gegenprobe plus manuelle Annotationen und unabhängiger Szenentest |
| **Bildnutzen** | Frontbild vorhanden, aber keine verifizierte Bild–Track-ID-Zuordnung | Text-/Bild-Ablationen und Groundingtests |
| **Aussagekraft** | kleines Ereignissubset, Ground Truth der betrachteten Logs noch Entwurf | annotierte Szenenvielfalt, Gruppen-Split und faire Qualitäts-/Latenzmetriken |

## 14. Rechercheumfang, Quellenqualität und Lesereihenfolge

Diese Übersicht ist eine fokussierte Recherche, kein als vollständig behaupteter systematischer Review. Gesucht wurde nach LLM-/VLM-Driving, strukturiertem Szenen-Prompting, visuellem Grounding, lokalen kleinen Modellen, Echtzeitrobotik, visueller Tokenreduktion, Action-Repräsentationen und Inferenzprofilierung. Berücksichtigt wurden Arbeiten von 2022 bis zum Recherchezeitpunkt sowie aktuelle offizielle Model-Cards und Runtime-Dokumentation.

Verwendete Quellen sind Originalpaper auf arXiv/OpenReview beziehungsweise Konferenzseiten, Autorenprojekte, offizielle Repositories und Model-Cards der Modellhersteller. Suchtreffer aus Blogs Dritter, Reddit oder automatisch erzeugten Paper-Zusammenfassungen dienten nicht als Beleg für die hier angegebenen Resultate. Hersteller-/Autorenblogs sind als Implementierungsquelle von begutachteter Forschung zu unterscheiden. ArXiv-Jahr und Publikationsjahr können auseinanderliegen; mehrere wichtige Messungen wurden deshalb ausdrücklich an eine Fassung gebunden.

**Lesereihenfolge für den Related-Work-Abschnitt:** D1 FastDrive → D2 DriveVLM-Dual → D3 Senna → D12 DriveBench → P3 FastVLM → R1 OpenVLA-OFT → R2 SmolVLA → D11 FlashDrive. Danach D4/D5 für wissens- und toolgestützte Entscheidungsarchitekturen und P1/P2 für visuelle Objektzuordnung.

Die Tabellen enthalten **26 Forschungsarbeiten beziehungsweise Forschungsprojekte**: D1–D12, R1–R6 und P1–P8. Hinzu kommen die verlinkten offiziellen Model-Cards und Backend-Dokumentationen. Jede Tabellenzeile enthält den direkten Primärlink; konkrete Geschwindigkeiten sind zusätzlich bei ihrer Messbeschreibung verlinkt. Für die finale Bibliografie die tatsächlich zitierte Fassung und, soweit verfügbar, die Konferenz-/Journalfassung übernehmen.
