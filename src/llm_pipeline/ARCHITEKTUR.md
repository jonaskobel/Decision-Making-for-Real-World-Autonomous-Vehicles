# Architektur-Erweiterung: Von der Szene zum LLM-Experiment

Dieses Dokument ergänzt die
[Architektur der Scene Pipeline](../scene_pipeline/ARCHITEKTUR.md).
Es beschreibt die implementierte LLM-Pipeline und ihre Schnittstellen.
Die Gestaltungsregeln stehen in
[CODING_PRINCIPLES.md](../../CODING_PRINCIPLES.md).

## 1. Ziel und Zuständigkeiten

Die Scene Pipeline entscheidet, wann eine Situation interessant ist, welche
Objekte relevant sind und welche Messinformationen zum Entscheidungszeitpunkt
bekannt waren. Sie exportiert ein Sample.

Die LLM-Pipeline verwendet dieses Sample für kontrollierte Versuche:

1. Gespeicherte Szeneninformationen laden.
2. Python-Templates, System-Prompts und Aktionssets auswählen.
3. Mehrere vollständige Prompt-Strings erzeugen und das Kamerabild zuordnen.
4. Jeden Prompt mit jedem konfigurierten Modell bearbeiten.
5. Antworten, Parameter, Laufzeiten und Fehler speichern.
6. Antworten der manuellen Ground Truth gegenüberstellen.
7. Ein Markdown-Dokument für die Auswertung und Template-Überarbeitung erstellen.

Die Relevanz wird dabei nicht erneut berechnet. Ein anderer Prompt ändert
nicht die Messwerte, den Bestätigungszeitpunkt oder die ausgewählte Objektmenge.

## 2. Gesamtgraph

```mermaid
flowchart TD
    Bag[ROS-Bag] --> Scene[ScenePipeline: Replay und Trigger]
    Scene --> Analysis[Analyse: Relevanz und Verkehrskontext]
    Analysis --> Builder[SampleBuilder]
    Builder --> Data[SampleData: relevante Fakten]
    Builder --> Sample[LLMSample: Daten, Bild, Plots, Manifest]
    Sample --> Writer[SampleWriter]
    Writer --> Disk[Sample-Verzeichnis]
    Disk --> Loader[SampleLoader]

    Config[ExperimentConfig] --> Manager[TemplateManager]
    Manager --> Templates[Registrierte Python-Templates]
    Systems[SystemPromptLoader] --> Prompt[PromptBuilder]
    Actions[ActionSetLoader] --> Prompt
    Templates --> Prompt
    Loader --> Prompt
    Prompt --> Prepared[PreparedPrompt: String, Bild und Herkunft]
    Prepared --> Archive[ExperimentWriter: Eingaben sichern]
    Archive --> Runner[ModelRunner]
    Runner --> Models[Qwen oder Gemma Adapter]
    Models --> Result[ModelResult]
    Result --> Validation[compare_output]
    GT[Manuelle ground_truth.yaml] --> Validation
    Validation --> Saved[Antwort und Gegenüberstellung speichern]
    Saved --> Review[ReviewExporter]
    Archive --> Review
    Review --> Markdown[review.md]
    Markdown --> Human[Codex und Nutzer: neue Template-Version]
    Human -. explizit registrieren .-> Manager
```

`LLMPipeline` koordiniert diese Schritte. Der `SampleBuilder` importiert
keine Templates, der `TemplateManager` ruft keine Modelle auf, und die
Templates lesen keine Ground Truth.

## 3. Gemeinsame Datenverträge

### SampleData: Fakten für die Templates

Definiert in [scene_pipeline/types.py](../scene_pipeline/types.py).

| Feld | Inhalt |
|---|---|
| `scene` | Validierte Szenenbeschreibung: Ego, Route, Spuren, relevante Objekte, Ampel, Kreuzung, Wartezeit und Analysekontext. |
| `camera` | Verfügbarkeit, Zeitstempel und Alter des ausgewählten Bildes. |
| `quality` | Auswahlregel, ausgeschlossene unsichere Objekte und gegebenenfalls Geometrieverfügbarkeit. |
| `objects` | Zugriff auf die ausgewählten Objektbeschreibungen. |
| `object_ids` | Sample-lokale IDs dieser Objekte in stabiler Reihenfolge. |
| `to_dict()` | Unabhängige JSON-kompatible Kopie für Speicherung oder Darstellung. |

`SampleData` enthält alle im aktuellen Exportvertrag vorgesehenen Fakten,
aber kein vollständiges ROS-Archiv. Neue fachliche Informationen werden zunächst
in Extraktion/Analyse ergänzt und anschließend ausdrücklich in Datenvertrag,
Schema und Export aufgenommen. Die Template-Registrierung erzeugt keine
fehlenden Karten-, Spur- oder Bildinterpretationen.

Alle Fakten werden vor der Modellverarbeitung aus dem laufenden Szenenzustand
kopiert. Die Dataclass ist eingefroren; enthaltene Mappings sind nicht technisch
tief unveränderlich. Für Templates gelten sie als schreibgeschützt.
`PromptBuilder` übergibt zusätzlich eine unabhängige Kopie und erkennt
nachträgliche Änderungen durch das Template.

### Ausschließlich relevante Objekte

Die neue Ausgabe verwendet `analysis.relevant`. Die bisherigen
`analysis.uncertain`-Objekte bleiben im Analysekontext erhalten, gehören aber
nicht zur Objektliste des Prompts. Ihre Anzahl wird unter
`quality.excluded_uncertain_count` dokumentiert.

Der Gesamtplot zeigt weiterhin den vollständigen darstellbaren Kontext.
Der Relevanzplot und das neu erzeugte Szenen-JSON verwenden dieselbe
Relevanzmaske. Bestehende JSON- und HTML-Dateien werden nicht rückwirkend geändert.

Beim Laden älterer Samples entfernt `build_sample_data()` ausdrücklich mit
`relevance.status = unknown` markierte Objekte. Die ursprünglichen IDs der
verbleibenden Objekte bleiben erhalten. Blockiererreferenzen auf ausgeschlossene
Objekte werden entfernt. Eine entfernte primäre Referenz wird `null);
es wird kein neuer primärer Blockierer geraten.

Ein leeres Ergebnis bedeutet „keine als relevant ausgewählten Objekte“.
Es bedeutet nicht „die Straße ist frei“.

### LLMSample und LoadedSample

`LLMSample` bleibt das Ergebnis des SampleBuilders: Zusammenfassung, Manifest,
JPEG, Plotly-Figuren und zusätzlich `data: SampleData`.
`summary` bleibt für bisherige Aufrufer verfügbar.

`LoadedSample` ist die Dateiansicht desselben Exports: Sample-ID, Verzeichnis,
`SampleData`, Bildpfad und Manifest. Der Loader öffnet keine ROS-Dateien
und liest keine manuellen Annotationen.

### PreparedPrompt und ModelResult

| Typ | Wesentliche Felder |
|---|---|
| `PreparedPrompt` | Sample-ID, Varianten-ID, fertiger String, optionaler Bildpfad, an Objekt-IDs gebundenes Antwortschema, Herkunft. |
| `ModelResult` | Tatsächliche Modell-ID, Status, unveränderter Antworttext, Laufzeit und optionaler technischer Fehler. |

Ein fehlerhafter Modellaufruf kann bereits Teiltext geliefert haben. Dieser
bleibt erhalten und wird nicht als erfolgreiche Antwort ausgegeben.

## 4. Modulaufbau

```text
src/llm_pipeline/
├── config.py             Konfiguration und Parameterprüfung
├── types.py              Kleine gemeinsame Übergabetypen
├── sample_loader.py      Abgeschlossene Samples finden und laden
├── pipeline.py           Verarbeitungsschritte koordinieren
├── writer.py             Experimentartefakte speichern
├── run_loader.py         Bereits gespeicherte Prompts/Antworten laden
├── validation.py         Ground Truth prüfen und Antworten gegenüberstellen
├── review.py             Markdown-Paket für die Nachbetrachtung
├── __main__.py           prepare / run / validate / review
├── prompting/
│   ├── manager.py        Explizite Template-Registry
│   ├── loaders.py        System-Prompt und Aktionsset laden
│   ├── builder.py        Template aufrufen und Bild zuordnen
│   ├── formatting.py     Gemeinsam verwendete Darstellungsfunktionen
│   └── templates/
│       ├── full_json.py
│       ├── compact_facts.py
│       ├── maneuver_alternatives.py
│       ├── minimal_facts.py
│       ├── readable_scene.py
│       └── staged_assessment.py
├── inference/
│   ├── registry.py       Vorhandene Modellwrapper adaptieren
│   └── runner.py         Modell-Lebenszyklus und Generierung
└── tests/
```

Die versionierten Eingaben stehen außerhalb des Python-Pakets:

```text
experiments/
├── configs/baseline.yaml
├── system_prompts/semantic_advisor_v1.md
└── actions/semantic_maneuvers_v1.yaml
```

Die Ressourcenwurzel wird relativ zur Experiment-Konfiguration aufgelöst.
Es gibt keine Suche nach beliebigen Python-Dateien oder automatische
Ausführung eines von einem Modell erzeugten Templates.

## 5. System-Prompts und Aktionssets

`SystemPromptLoader.load(reference)` liest die vollständige Markdown-Datei
und liefert `SystemPrompt(reference, text)`.

`ActionSetLoader.load(reference)` liest eine vollständige YAML-Datei mit:

- versionsgebundener `id`;
- `text`: Entscheidungen, Definitionen und Bedeutung der Antwortcodes;
- `response_schema` oder `response_schema_file`: genau eine Quelle für das
  JSON Schema der Modellantwort. Dateireferenzen sind lokal im Aktionsverzeichnis.
- optional `output_instructions`: kurze Ausgabeanweisung anstelle des Schemas im
  Modell-Prompt. Die vollständige Validierung und der gespeicherte Vertrag bleiben erhalten.

Das Aktionsset definiert sein eigenes objektförmiges Antwortschema einschließlich
Pflichtfeldern. Der Loader prüft diesen Vertrag ohne festgelegte Feldnamen.
`semantic_maneuvers_v1` umfasst `scene_interpretation`, `recommendation`,
Begründungen, ausstehende Prüfungen und Evidenzkonflikte.
`semantic_maneuvers_v2` verwendet neun einzelne Codes für Aktion, Grund,
Szenentyp und Spurkontext mit Evidenz beziehungsweise verpflichtender Vermutung.
`semantic_maneuvers_v3` ergänzt `justify_left` und `justify_right` als einzelne
Codes für die Bewertung beider Alternativen. Es unterscheidet wieder Spurwechsel
in eine benachbarte gleichgerichtete Spur vom sonstigen Vorbeifahren. CANDIDATE
und ACTOR_CHECK bleiben Planungskandidaten; bei einer lokalen Blockade schließen
sie WAIT/STOP aus. Die Konfiguration steht in `experiments/configs/scene_labels_v3.yaml`.
Der kurze v3-Aktionssatz verweist auf ein separates Prüfschema. Nur die knappen
Code- und Ausgabeanweisungen gelangen in den Prompt; das vollständige Schema
wird vom Loader aufgelöst und für Validierung und Run-Provenienz gespeichert.
Die passende Kombination aus v2-System-Prompt und Templates steht in
`experiments/configs/scene_labels_v2.yaml`; der Builder prüft die im Aktionsset
deklarierten `compatibility.system_prompt`- und `compatibility.templates`-Referenzen.

Alle vier Standard-Templates erhalten dasselbe Aktionsset.
`semantic_maneuvers_v1` basiert auf den vorgegebenen Beispielen. Der dort
szenenspezifische Code `CHECK_O1_INTERACTION` wurde für den allgemeinen Vertrag
zu `CHECK_OBJECT_INTERACTION` verallgemeinert; die betroffenen Akteure werden
über `supporting_object_ids` angegeben.

Wenn das Schema `supporting_object_ids` enthält, entstehen seine erlaubten
Objekt-IDs erst beim Promptaufbau. Ohne dieses Feld wird keine Referenzliste ergänzt.
Bei einer leeren Objektmenge akzeptiert das Schema ausschließlich eine leere
Referenzliste. Feste IDs wie O1–O4 werden nicht in neue Samples übernommen.

## 6. Python-Templates

Die gemeinsame Schnittstelle lautet:

```python
def build_prompt(
    sample: SampleData,
    actions: ActionSet,
    system_prompt: SystemPrompt,
) -> str:
    ...
```

| Template | Aufbau |
|---|---|
| `full_json_v1` | Vollständiger aktueller SampleData-Vertrag als JSON. |
| `compact_facts_v1` | Abschnitte für Ego, Route, Spur, Objekte, Verkehr und Messkontext. |
| `maneuver_alternatives_v1` | Fakten zuerst nach Manöveralternativen angeordnet; vollständige relevante Fakten folgen. |
| `staged_assessment_v1` | Drei Bewertungsanweisungen und strukturierte Szenendaten in einem einzigen Modellaufruf. |
| `minimal_facts_v1` | Sparse named facts, three significant digits and one line per actor; paired with the compact action-only resources. |
| `minimal_facts_v2` | Same sparse renderer, explicitly paired with the new five-action bypass contract and short system prompt. |
| `readable_scene_v1` | One measurement per line, spatial words, descriptive relevance terms and natural-language definitions for five actions. |
| `readable_scene_single_line_v1` | Same renderer and resources, one complete line per actor; other sections retain their readable layout. |

Die Templates besitzen kleine Hilfsfunktionen, beispielsweise
`describe_ego`, `describe_objects` und `describe_current_corridor`.
Gemeinsame Regeln für unbekannte Werte, JSON und Antwortschemas liegen in
`formatting.py`.

Ein Template darf Abschnitte sortieren, gruppieren und sprachlich formulieren.
Es darf keine Objekt-Relevanz neu bewerten, keine unbelegten Spurfakten
ergänzen, keine Dateien laden und keine Modellentscheidung vorwegnehmen.
Neue fachliche Berechnungen gehören in die Szenenanalyse.

`None` bleibt im JSON `null` und in der Faktendarstellung `unknown`.
The opt-in `minimal_facts_v1` presentation instead omits unknown mapping fields,
with missing=unknown defined in its system prompt. It preserves false/zero,
positional null placeholders and duration lower bounds; archived SampleData
retains its original schema and precision.
`readable_scene_v1` also omits unknown optional fields, while explicitly reporting
unknown ego signal state. It preserves positive duration bounds with conservative
truncation and includes known route/left-lane facts as readable lines.
Ein unbekannter rückwärtiger Abstand wird nicht als sicher oder unsicher geraten.
Leere Beobachtungslisten sind keine Abwesenheitsbelege.

## 7. TemplateManager und PromptBuilder

`TemplateManager.select(reference)` gibt ein registriertes `Template`
zurück. Die Registry verknüpft sichtbare Versionsnamen mit Python-Funktionen.

`PromptBuilder.build(sample, variant)`:

1. Wählt das Template.
2. Lädt System-Prompt und Aktionsset.
3. Prüft, ob ein angefordertes Bild vorhanden ist.
4. Setzt `camera.attached_to_prompt` passend zur tatsächlichen Variante.
5. Ruft das Template mit kopierten Fakten auf.
6. Prüft String-Rückgabe und unveränderte Fakten.
7. Bindet das Antwortschema an die vorhandenen Objekt-IDs.
8. Liefert Text, Bildreferenz und Herkunft als `PreparedPrompt`.

Der Template-Rückgabewert ist ausdrücklich ein String. Technische Modellrollen
werden nicht aus Textüberschriften wie SYSTEM oder USER herausgeraten.
Die vorhandenen Modellwrapper wenden ihr Modell-Chatformat einmal an.

Die Herkunft enthält exakte Ressourceninhalte, Prompt-/Bildhashes und einen
Snapshot der Python-Dateien aus `prompting/` einschließlich des ausgewählten
Templates. Änderungen an Hilfsfunktionen sind dadurch nachvollziehbar.
Bei extern registrierten Templates wird deren Quelldatei zusätzlich gespeichert;
externe Hilfspakete werden nicht automatisch vollständig archiviert.

## 8. Experiment-Konfiguration und Ablauf

`ExperimentConfig` enthält:

- Ressourcenverzeichnis;
- explizite `VariantConfig`-Kombinationen;
- geordnete `ModelConfig`-Einträge.

Eine Variante verbindet Template, System-Prompt, Aktionsset und Bildverwendung.
Dadurch lässt sich beispielsweise nur die Darstellungsform ändern, während
System-Prompt und Aktionen konstant bleiben.

`LLMPipeline.run(..., run_models=False)` erzeugt sämtliche Prompts, sichert
die Eingaben und erstellt Reviews. Es lädt keine Modelle.

Mit `run_models=True` wird das kartesische Produkt abgearbeitet:

```text
für jedes Modell:
    Modell einmal laden
    für jeden vorbereiteten Prompt aller Samples:
        Antwort erzeugen
        Antwort und Gegenüberstellung sofort speichern
    Modell in finally entladen
```

Alle Samples werden vor dem ersten Modellaufruf geladen und alle Prompttexte
vorbereitet. Doppelte Sample-IDs in einem Lauf werden abgelehnt, damit Ergebnisse
nicht versehentlich verschiedenen historischen Exporten zugeordnet werden.

Für sehr große Datensätze kann der Aufrufer begrenzte Sample-Gruppen übergeben.
Diese erste Implementierung hält die vorbereiteten Texte einer Gruppe im RAM.
Bilder werden pro Sample einmal in den Run kopiert und erst bei der Inferenz
in Pixel umgewandelt. Es werden keine ROS-Bags pro Prompt erneut geladen.

## 9. Modelle und Ressourcenlebensdauer

Die Registry enthält:

| Registry-ID | Vorhandener Wrapper | Konfigurierte Gewichte |
|---|---|---|
| `qwen35_9b` | `QWEN_359B` | `mlx-community/Qwen3.5-9B-MLX-4bit` |
| `gemma4_12b` | `GEMMA_4_12B` | `mlx-community/gemma-4-12B-it-4bit` |

Import und Laden erfolgen erst beim tatsächlichen Modelllauf.
Der Adapter übersetzt `ModelConfig` in die jeweilige bestehende
`GenerationOptions`-Klasse und übergibt String und optionales PIL-Bild.

Der Vertrag für weitere Modelle lautet:

```python
model_id: str
load() -> None
generate(prompt: PreparedPrompt) -> Iterator[str]
unload() -> None
```

Die Factory erzeugt eine ungeladene Session. `ModelRunner` besitzt den
Lebenszyklus. Ein Fehler beim Generieren bleibt als `status = error`
mit unverändertem Teiltext sichtbar. Nach einem Ladefehler werden alle
betroffenen Anfragen mit diesem Fehler dokumentiert.

`unload()` läuft auch nach einem Fehler im Ergebnis-Writer. Ein Fehler beim
Entladen wird weitergereicht; der nächste Modelllauf startet dann nicht
unbemerkt mit möglicherweise belegtem Speicher.

`elapsed_s` erfasst Bilddecodierung und Generierung, nicht das Laden der
Modellgewichte. Ladezeiten werden separat im Abschlussmanifest festgehalten.
Die Auswahlqualität wird daraus nicht abgeleitet.

## 10. Dateien pro Sample und Lauf

```text
sample_<id>/
├── scene.json
├── sample_data.json
├── camera.jpg
├── scene_all.html
├── scene_relevant.html
├── manifest.json
├── ground_truth.yaml
└── llm_runs/
    └── <run_id>/
        ├── sample_data.json
        ├── source_manifest.json
        ├── camera.jpg
        ├── ground_truth.yaml
        ├── prepared.json
        ├── prompts/
        │   └── <variant_id>/
        │       ├── prompt.txt
        │       ├── response_schema.json
        │       └── provenance.json
        ├── models/
        │   └── <model_id>/<variant_id>/
        │       ├── response.txt
        │       ├── result.json
        │       └── validation.json
        ├── review.md
        ├── completed.json
        └── validations/
            └── <validation_id>/
                ├── ground_truth.yaml
                ├── models/<model_id>/<variant_id>/validation.json
                └── review.md
```

Bilddateien sind optional für reine Textversuche. Ein konfigurierter Bildversuch
ohne Bild bricht mit einer verständlichen Fehlermeldung ab.

`prepared.json` kennzeichnet vollständig vorbereitete Eingaben.
`completed.json` erscheint erst nach dem gesamten Ablauf und Review-Export.
Sein Status unterscheidet `prepared_only`, `finished` und
`finished_with_errors`. Ein fehlendes Abschlussmanifest zeigt einen
unterbrochenen Lauf an. Einzelne bis dahin gespeicherte Antworten bleiben nutzbar.

Vorhandene Läufe werden nicht überschrieben. Es gibt derzeit keine automatische
Wiederaufnahme unvollständiger Läufe; dafür einen neuen Run starten.

## 11. Manuelle Ground Truth und neutrale Validation

Beim ersten Experiment entsteht, sofern noch keine Datei existiert:

```yaml
schema_version: '1.0'
sample_id: sample_...
action_set: semantic_maneuvers_v1
status: draft
description: ''
expected:
  scene_interpretation: null
  recommendation: null
```

Der Inhalt wird manuell ergänzt. Erst `status: complete`, eine
Situationsbeschreibung und gültige erwartete Werte erlauben den Vergleich.
Weitere erwartete Felder aus dem Antwortschema können ergänzt werden.
Die Pipeline trägt niemals Modellvorhersagen als Ground Truth ein.

V1 behält die beiden gezeigten Mindestfelder bei. Für andere Antwortverträge
werden die Pflichtfelder aus dem gewählten Schema übernommen; ein neuer
V2-Entwurf enthält somit alle neun Felder. Eine vollständige V2-Referenz muss
alle neun gültig ausfüllen. Vorhandene Annotationen werden unverändert erhalten;
andere Aktionsset-Versionen werden als inkompatibel ausgewiesen. Mengen mehrerer
akzeptabler Vermutungen sind im Vergleich derzeit noch nicht implementiert.

Jeder Run erhält eine Kopie der zum Start verfügbaren Annotation.
Damit verändert eine spätere Bearbeitung nicht die historische Gegenüberstellung.
Bei Versuchen mit unterschiedlichen Aktionssets wird eine Annotation nur
mit ihrer ausdrücklich referenzierten Version verglichen.

`compare_output(result, prompt, ground_truth)` trennt:

1. Technischen Erfolg des Modellaufrufs.
2. Strikte JSON-Parsebarkeit und Einhaltung des Antwortschemas.
3. Status der Annotation: missing, draft, complete, incompatible oder invalid.
4. Erwartete und tatsächlich ausgegebene Felder.
5. Manuelle Situationsbeschreibung und Modellbegründung.

Markdown-Codezäune, zusätzliche Prosa oder ungültige Objekt-IDs werden nicht
still repariert. Die Originalantwort bleibt gespeichert. Ein formal gültiges
JSON gilt nicht automatisch als fachlich richtige Entscheidung.

`metrics` ist zunächst `null`. Spätere KPI-Funktionen können im selben
Validierungsmodul auf der geprüften Antwort und vollständiger Ground Truth
aufbauen. Der Template- und Modellcode muss dafür nicht verändert werden.

## 12. Review und neue Templates

`ReviewExporter.export(directory)` akzeptiert sowohl einen Sample-Ordner
ohne Modellantwort als auch einen vorbereiteten LLM-Run.

Das Markdown enthält:

- relevante Szenenfakten und Qualitätsinformationen;
- einen relativen Link auf das Kamerabild und vorhandene Szenenplots;
- den exakt verwendeten Prompt;
- Systemtext, Aktionsset, ausgewählten Python-Quelltext und Hashes;
- vorhandene Modellantworten, Laufzeiten und Gegenüberstellungen;
- einen Auftrag zur Erstellung einer neuen Template-Version.

Die Bilddatei wird verlinkt, nicht als Base64 in das Markdown eingebettet.
Beim Weitergeben den Sample-/Run-Ordner mitgeben oder das Bild zusätzlich
bereitstellen. Das Laden des Markdown allein überträgt nicht automatisch
Bildpixel an ein anderes System.

Codex kann daraus ein neues Python-Template entwickeln. Die Registrierung
und der nächste Testlauf bleiben explizite Schritte. Ein Review darf
Ground Truth enthalten; ein Prompt darf sie nicht enthalten.
Neue Varianten auch an zurückgehaltenen Szenen prüfen, damit keine
szenenspezifischen Sollantworten in Templates eingebaut werden.

## 13. Verwendung aus Python

```python
from pathlib import Path
from llm_pipeline.config import load_config
from llm_pipeline.pipeline import LLMPipeline

config = load_config("experiments/configs/baseline.yaml")
pipeline = LLMPipeline(config)

outputs = pipeline.run(
    (Path("samples/mein_lauf/sample_..."),),
    run_models=False,
)
```

Die Scene Pipeline kann unmittelbar vorgeschaltet werden:

```python
sample_paths = tuple(writer.write(sample) for sample in scene_pipeline.iter_samples(source))
if sample_paths:
    outputs = llm_pipeline.run(sample_paths, run_models=True)
```

Der tatsächliche Szenen-Einstieg ist `ScenePipeline.iter_samples(source)`.
Alternativ kann ein bestehendes Demo zuerst Samples exportieren und anschließend
der CLI-Aufruf aus [README.md](README.md) folgen.

## 14. Erweiterungen mit klarer Schnittstelle

### Neues Template

1. Neue Python-Datei unter `prompting/templates/` anlegen.
2. `build_prompt(sample, actions, system_prompt) -> str` implementieren.
3. Kleine beschreibende Hilfsfunktionen in derselben Datei halten.
4. Neue Versions-ID in `default_templates()` registrieren.
5. Variante in der Experiment-YAML hinzufügen.
6. Unbekannte Werte, leere Objektlisten und unveränderte Fakten prüfen.

Eine eigene `TemplateManager`-Instanz kann ebenfalls explizit an den
`PromptBuilder` übergeben werden. Vererbung ist nicht erforderlich.

### Neues Aktionsset oder neuer System-Prompt

Neue versionierte Ressourcendatei anlegen und in einer Variante referenzieren.
Die bestehenden Dateien nicht stillschweigend für historische Läufe umdeuten.
Bei geänderten Aktionsbedeutungen neue passende Ground Truth pflegen.

### Neues Modell

Eine Session mit load/generate/unload bereitstellen und eine Factory in
`default_models()` registrieren oder eine eigene Registry an `ModelRunner`
übergeben. Templates müssen den neuen Backend-Namen nicht kennen.

### Neue Szeneninformation

Extraktion und Analyse erweitern, die Bedeutung einschließlich Einheiten und
Unbekanntem festlegen, anschließend Szenenschema und Builder ergänzen.
Erst danach entscheiden, wie die Templates diese Information darstellen.
Das Template darf keine fehlenden Messungen selbst erzeugen.

## 15. Prüfungen und verbleibende Grenzen

Die automatisierten Tests verwenden echte synthetische Scene-Pipeline-Exports
und kontrollierte Modell-Sessions. Geprüft werden unter anderem:

- ausschließlich relevante Objekte und konsistente Referenzen;
- identische Faktengrundlage über vier Darstellungen;
- dynamische Antwortschemas, auch ohne Objekte;
- Schutz vor mutierenden Templates;
- keine Ground Truth in Modellprompts;
- Bildpflicht versus Textvariante;
- vollständiges Produkt aus Samples, Varianten und Modellen;
- einmaliges Laden je Modell und zuverlässiges Entladen;
- sichtbare Lade-, Generierungs- und Speicherfehler;
- nachträglicher Vergleich ohne erneute Modellaufrufe;
- Erhaltung vorhandener Ergebnisse.

Zusätzlich wurde die Vorbereitung mit Kopien vorhandener Scene-1- und
Scene-2-Samples geprüft. Dabei wurden keine Modellgewichte geladen.
Ein tatsächlicher GPU-/MLX-Inferenzlauf ist gesondert in der Zielumgebung
zu prüfen; die Testmodelle belegen keine Fahrentscheidungsqualität.

Die erste Version bietet keine automatischen Qualitäts-KPIs, keine automatische
Template-Optimierung, keinen verlustlosen ROS-Datenspeicher und keine
Garantie deterministischer Modellantworten. Sie speichert die Eingaben und
Generierungsparameter nachvollziehbar, damit Versuche verglichen werden können.
