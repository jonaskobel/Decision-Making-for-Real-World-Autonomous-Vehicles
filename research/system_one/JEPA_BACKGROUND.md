# Hintergrundrecherche: JEPA und Weltmodelle

**Korrektur vom 11. November 2026:** Die ursprüngliche Recherche hat „Jev“ fälschlich als möglichen Verweis auf JEPA behandelt. Gemeint ist **Jev von TypeSafe AI**. Die [korrigierte zweite Recherche](README.md) behandelt dieses Modell und den realistischen Umfang mit 35 Edge Cases, acht Wochen und der verfügbaren Hardware. Dieses Dokument bleibt als zusätzliche Hintergrundrecherche zu JEPA erhalten; seine Empfehlung zum Training eines eigenen Klassifikators ist keine Empfehlung für den inzwischen geklärten Projektumfang.

**Recherchestand: 11. November 2026.** Die folgenden Inhalte betreffen Repräsentations- und Weltmodelle. Es wurden dafür keine neuen Modelle heruntergeladen, trainiert oder vermessen.

## 1. Antworten auf die fünf Projektfragen

| Frage | Ergebnis der Recherche |
|---|---|
| **Welche Modelle gibt es?** | V-JEPA 2/2.1 als Merkmalsextraktoren, V-JEPA 2-AC/DINO-WM/LeWorldModel als Weltmodelle, Drive-JEPA/WA-JEPA/AD-E2E-JEPA als Driving-Ansätze und DiffusionDrive als direkter Trajektorienplaner. Für einen kleinen Einstieg: ein eigener numerischer Klassifikator oder DINOv3/V-JEPA mit trainiertem Entscheidungskopf. |
| **Wie sieht der Input aus?** | Numerische Objektdaten mit Gültigkeitsmasken und optional ein Bild oder eine kausale Videosequenz. Die aktuellen `SampleData` lassen sich weitgehend wiederverwenden. Ein JEPA-Encoder erhält Bild-/Videotensoren, nicht den heutigen Systemprompt. |
| **Wie sieht die Antwort aus?** | Ein Encoder liefert zunächst Embeddings. Erst ein trainierter Kopf liefert Interpretations-/Manöverklassen, Scores oder Objektzuordnungen. Ein Weltmodell liefert vorhergesagte latente Zustände; ein Planner daraus Trajektorien. JSON kann ein normaler Serializer erzeugen. |
| **Wie hoch ist der Aufwand?** | Numerische Baseline: gering bis mittel. Eingefrorener Bild-/Videoencoder plus eigener Kopf: mittel, vor allem wegen Annotation und Datenaufbereitung. Vollständiger Weltmodell- oder Driving-Planner: hoch bis sehr hoch. Kein untersuchtes allgemeines JEPA ist ein direkt austauschbarer Chat-Berater für das aktuelle Aktionsschema. |
| **Sinkt die Inferenzzeit?** | Plausibel bei einer kleinen, direkt vorhersagenden Policy ohne autoregressive Textausgabe. Nicht automatisch bei einem Weltmodell mit vielen simulierten Kandidaten. Eine System-1/System-2-Kaskade hilft nur, wenn nicht weiterhin jeder Fall auf das langsame VLM warten muss. |

**Empfehlung für den Projektumfang:** zunächst einen schnellen, überwacht trainierten Szenenklassifikator auf vorhandenen Fakten als Baseline bauen; dann einen kleinen eingefrorenen Bildencoder und gegebenenfalls V-JEPA 2.1 ergänzen. Das Ziel bleibt eine **semantische Interpretation beziehungsweise ein Manöverkandidat**, während Autoware die Ausführung prüft. Ein eigener latenter Fahrplaner wäre ein deutlich größerer Forschungsgegenstand.

## 2. Was „System One“ und JEPA jeweils bedeuten

**System One / System 1** bezeichnet hier einen schnellen Verarbeitungspfad, etwa eine direkt vorhersagende Policy. **JEPA** steht für *Joint-Embedding Predictive Architecture*: Ein Modell lernt, Repräsentationen nicht beobachteter oder zukünftiger Inhalte vorherzusagen. Das ist zunächst ein Lern- und Repräsentationsansatz, keine vollständige Fahrentscheidungsschnittstelle.

Die Unterscheidung ist praktisch wichtig:

| Komponente | Vereinfacht | Ergebnis |
|---|---|---|
| Repräsentationsencoder | `z = encoder(observation)` | latente Merkmale |
| Aktionskonditioniertes Weltmodell | `z_next = predictor(z, action)` | vorhergesagte latente Zustände |
| Direkter Entscheidungskopf | `decision = head(z, structured_state)` | Klassen, Scores oder Aktionen |
| Modellbasierter Planner | Kandidaten vorhersagen und anhand eines Ziels bewerten | ausgewählte Aktionsfolge / Trajektorie |

Ein Weltmodell kann einen teuren Suchprozess enthalten. Es wird daher nicht allein durch die Bezeichnung JEPA zum schnellen System 1. Im Gegensatz dazu kann ein kleiner gelernter Kopf einen einzigen Inferenzdurchlauf benötigen. Die Trennung von langsamem Verständnis und schneller Aktion ist beispielsweise in [GR00T N1](https://developer.nvidia.com/blog/accelerate-generalist-humanoid-robot-development-with-nvidia-isaac-gr00t-n1/) ausdrücklich als System-2-VLM und System-1-Diffusion-Transformer umgesetzt; die veröffentlichten Aktionen betreffen dort Humanoidroboter.

## 3. Modelle und ihr konkreter Nutzen

### 3.1 Repräsentationen: am besten an die eigene Aufgabe anpassbar

| Modell / Primärquelle | Verfügbare Varianten / Input | Output und notwendige Ergänzung | Bewertung für das Projekt |
|---|---|---|---|
| **V-JEPA 2.1**, Mur-Labadia et al., 2026: [Paper](https://arxiv.org/html/2603.14482v1), [offizieller Code und Gewichte](https://github.com/facebookresearch/vjepa2) | veröffentlichte ViT-B/16 80M, ViT-L/16 300M, ViT-g/16 1B und ViT-G/16 2B; Bild-/Videorepräsentationen, veröffentlichte Modelle mit 384er Auflösung | räumlich-zeitliche Features; eigener Fahrklassifikator oder Planner notwendig | **Erster JEPA-Kandidat: ViT-B oder ViT-L mit eingefrorenem Encoder und kleinem trainiertem Kopf.** Zeitliches Verständnis separat gegen ein Einzelbild testen. |
| **V-JEPA 2**, Assran et al., 2025: [Paper](https://arxiv.org/abs/2506.09985), [Model-Card](https://huggingface.co/facebook/vjepa2-vitl-fpc64-256) | 300M, 600M und 1B; beispielsweise `facebook/vjepa2-vitl-fpc64-256` für Videofeatures | Embeddings; veröffentlichte allgemeine Klassifikationsprobes haben andere Labels als dieses Projekt | ältere, gut dokumentierte Gegenprobe. Nicht mit dem separat nachtrainierten aktionskonditionierten Modell verwechseln. |
| **DINOv3**, Meta, 2025: [offizielles Repository](https://github.com/facebookresearch/dinov3) | unter anderem ViT-S/16 21M und ViT-B/16 86M; auch ConvNeXt-Varianten; einzelnes Bild | globale / Patch-Features; eigener Fusions- und Klassifikationskopf | **Sehr sinnvolle leichte Bildbaseline.** Kein JEPA und kein Weltmodell; dadurch lässt sich testen, ob zeitliche JEPA-Features überhaupt zusätzlichen Nutzen bringen. |
| **Eigener MLP-/Deep-Sets-Klassifikator**: [Zaheer et al., Deep Sets](https://arxiv.org/abs/1703.06114) als Mengenarchitektur | heutige numerische Objektdaten, Ego-/Spurkontext, Gültigkeitsmasken; kein Bild erforderlich | direkt gelernte Szenen- oder Manöverklassen | geringster zusätzlicher Modellaufwand. Deep Sets behandelt Objekte als Menge statt als bedeutungsvolle Listenreihenfolge. Keine fertigen Driving-Gewichte; Labels müssen bereitgestellt werden. |

Wichtig: Die V-JEPA-Demo berechnet Features und setzt für Klassifikation zusätzlich einen passenden Klassifikator auf. Das sichtbare Klassenwort stammt nicht ohne weiteres aus dem selbstüberwachten Encoder. Für die Implementierung ist die [offizielle Inferenzdemo](https://github.com/facebookresearch/vjepa2/blob/main/notebooks/vjepa2_demo.py) mit Video-Preprocessing maßgeblich; automatisch erzeugte allgemeine Modellseiten-Snippets sind kein verifizierter Fahradapter.

### 3.2 Weltmodelle: interessant, aber keine fertigen Antworten auf „WAIT oder Spurwechsel?“

| Modell / Primärquelle | Was es kann | Warum der Aufwand höher ist |
|---|---|---|
| **V-JEPA 2-AC**, [Paper](https://arxiv.org/abs/2506.09985), [Code](https://github.com/facebookresearch/vjepa2) | latente Vorhersage unter Roboteraktionen; nachtrainierter ViT-g-Encoder; Bildziel-basierte Planung auf Franka-Armen | Die gelernten Aktionen beziehen sich auf Roboterinteraktion. Ein Fahrzeug braucht passende Aktionsdefinitionen und fahrbezogene Dynamikdaten. „Zero-shot“ in neuen Roboterumgebungen bedeutet nicht Zero-shot-Autofahren. |
| **DINO-WM**, Zhou et al., [Paper](https://arxiv.org/abs/2411.04983), 2024/2025 | lernt aus Offline-Trajektorien zukünftige DINOv2-Patchfeatures und optimiert Aktionssequenzen zum Beobachtungsziel | Zusätzlich zu Features werden Übergangsdynamik, Aktionen, Ziele und ein Planner benötigt. Ein beliebiger JSON-Snapshot genügt nicht. |
| **LeWorldModel / LeWM**, Maes et al., [Paper](https://arxiv.org/html/2603.19312v1), [Code und Checkpoints](https://github.com/lucas-maes/le-wm), 2026 | kompaktes etwa 15M-Weltmodell; Vorhersage in latenten Zuständen, Planung in untersuchten Kontrollumgebungen | attraktive Größe, aber verfügbare Beispiele wie PushT/TwoRoom sind keine Fahrszenen. Trotz kleinem Netzwerk entstehen Kosten durch Kandidatensuche und Rollouts. |

Ein fehlendes Ziel lässt sich nicht durch ein Weltmodell ersetzen. Es braucht beispielsweise eine Route, Zielpose, Bewertung von Fortschritt und Komfort sowie separate Konflikt- und Rechtsbedingungen. Das aktuelle `route.direction=null` darf nicht zu einer angenommenen Geradeausroute umgedeutet werden.

### 3.3 Modelle, die tatsächlich Fahrtrajektorien erzeugen

| Ansatz | Publizierter Input / Output | Verfügbarkeit und Integrationsbewertung |
|---|---|---|
| **Drive-JEPA**, Wang et al., 2026: [Paper v2](https://arxiv.org/html/2601.22032v2), [Code und Gewichte](https://github.com/linhanwang/Drive-JEPA) | untersuchtes Setup mit zwei Zeitpunkten der Frontkamera, 512×256; zusätzlich Ego-Status, Navigation, Geschwindigkeit und Beschleunigung; Ausgabe aus Trajektorienvorschlägen | NAVSIM-v1/v2-Code und Checkpoints sind laut Repository veröffentlicht. **Besonders passender Driving-Forschungskandidat**, weil Frontkameradaten bereits existieren. Trotzdem müssen Eingabezeitpunkte, Ego-/Navigationszustand, Referenzsystem und Fahrzeugdomäne angepasst werden. |
| **WA-JEPA**, Wang et al., 2026: [Paper v2](https://arxiv.org/html/2608.20974v2), [Code](https://github.com/AFARI-Research/WA-JEPA) | vier Kameras mit vier historischen Frames; acht zukünftige Punkte bei 2 Hz; gemeinsamer latenter Zukunfts-/Aktionspredictor | Code und Checkpoint werden im Repository angeboten. Mehransichtige historische Daten fehlen im heutigen Sampleformat. Hoher Aufwand. Paper und Repository nennen unterschiedliche V-JEPA-Initialisierungsstände; für Reproduktion müssen konkrete Config und Checkpoint festgeschrieben werden. |
| **AD-E2E-JEPA**, Zhu et al., 2026: [Paper](https://arxiv.org/html/2609.34085v1), [Code](https://github.com/HaoranZhuExplorer/AD-E2E-JEPA) | aktionskonditionierte Vorhersagen, zielkonditionierte Kandidatenbewertung und zusätzliche Imitation-Learning-Auswertung | wichtige Effizienzarbeit. **Die Zero-shot-Auswertung verwendet Ground-Truth-Zukunftsbilder als Ziele.** Ein solcher Oracle-Input ist im eigenen Online-Fahrzeug nicht verfügbar. Keine unmittelbar faire Alternative zum aktuellen kausalen Berater. |
| **DiffusionDrive**, Liao et al., CVPR 2025: [Paper v2](https://arxiv.org/html/2411.15139v2), [Code und Checkpoints](https://github.com/hustvl/DiffusionDrive) | NAVSIM-Version: drei Front-/Seitenkameraausschnitte und rasterisiertes BEV-LiDAR; acht Wegpunkte über vier Sekunden; zusätzlich camera-only nuScenes-Variante | direkter numerischer Planner ohne langen Textdecoder. Die beiden Varianten haben unterschiedliche Eingaben und Geschwindigkeiten. Die schnelle NAVSIM-Version lässt sich nicht mit dem einzelnen heutigen Frontbild betreiben. |

Diese Modelle ändern die Aufgabe: von **semantischer Manöverempfehlung** zu **Trajektorienplanung**. Für einen Vergleich mit dem bisherigen LLM müssen deshalb gemeinsame Bewertungsziele festgelegt werden. Aus einer links verlaufenden Trajektorie folgt beispielsweise nicht automatisch die semantische Klasse `CONSIDER_LANE_CHANGE_LEFT`: Es könnte auch eine Kurve oder lokale Umfahrung sein.

### 3.4 Roboter-System-1-Modelle als Architekturvorbild

[GR00T N1/N1.5](https://research.nvidia.com/labs/gear/gr00t-n1_5/), [SmolVLA](https://huggingface.co/blog/smolvla) und [OpenVLA-OFT](https://arxiv.org/html/2502.19645v1) zeigen, wie visuelle Repräsentationen und Zustände in kompakte Aktionsausgaben überführt werden. Sie sind für das Design einer schnellen Policy relevant. Ihre fertigen Aktionsköpfe erwarten jedoch Roboterzustände und erzeugen Roboteraktionen. Es genügt nicht, deren Gelenkvektor durch einen Autoware-Manövernamen zu ersetzen. Für dieses Projekt sind sie daher primär Related Work, keine ersten Integrationskandidaten.

## 4. Wie die aktuellen Informationen als Input nutzbar sind

### 4.1 Bereits vorhanden und weiterzuverwenden

| Vorhandene Information | Quelle im Projekt | Verwendung für System 1 |
|---|---|---|
| Objektklasse, relative Position, Distanz, Geschwindigkeit | [`SampleData.objects`](../../src/scene_pipeline/types.py), [`SummaryBuilder`](../../src/scene_pipeline/output/summary.py) | numerische Features; Klasse als Embedding oder One-hot, nicht als bedeutungsvolle Integergröße |
| Stillstandsdauer | [`TrackHistory`](../../src/scene_pipeline/state/history.py) | zeitliches Merkmal mit dem bestehenden Hinweis „beobachtete Untergrenze“ |
| Korridorüberschneidung und Konflikthinweise | [`EgoPathAnalyzer`](../../src/scene_pipeline/analysis/ego_path.py) | Geometriefeatures mit getrennter Known-/Unknown-Codierung |
| Ego-Geschwindigkeit, Gang, Wartezeit | Szenen-JSON | Egozustand; Gang als Kategorie, Wartezeit mit Unsicherheitssemantik |
| Route, Spur, Ampelzuordnung | Szenen-JSON / [`MapProvider`](../../src/scene_pipeline/interfaces.py) | explizite Fakten plus Masken; bei `null` unbekannt |
| aktuelles Frontbild | [`LLMSample.image_jpeg`](../../src/scene_pipeline/types.py), [`SampleBuilder`](../../src/scene_pipeline/output/sample.py) | dekodieren und mit dem Checkpoint-Processor in Bildtensor umwandeln |
| Zeitstempel und Qualitätsangaben | Manifest, `SampleData.camera`, `quality` | kausale Synchronisation und Routing bei veralteter / fehlender Evidenz |
| Trackinghistorie und Sensorströme | Roh-Bags und interner Pipelinezustand | Grundlage für neue Clip-/Trajektorienexporte; nicht bereits vollständig im Sample-JSON gespeichert |

`distance_m` ist aus `forward` und `left` redundant. Für eine Baseline kann es trotzdem enthalten sein; seinen zusätzlichen Nutzen gesondert prüfen. Meter, m/s und Sekunden müssen mit Trainingsstatistiken skaliert werden. Diese Statistiken nur auf Trainingsdaten fitten und zusammen mit dem Modell versionieren.

### 4.2 Eine kleine numerische Baseline

Beispiel eines **Entwurfs**, nicht eines bereits trainierten Modells:

```text
ego_features:     [ego_speed, waiting_time, gear_embedding, ...]
object_features:  [class_embedding, forward, left, distance, speed,
                  stationary_duration, corridor_overlap, predicted_conflict, ...]
object_mask:      welche Zeilen reale Objekte und welche Padding sind
known_mask:       pro Feld bekannt / unbekannt
context_features:[lane_direction, lane_legal, rear_gap, signal_state, ...]
```

Für das bekannte Beispiel:

```text
O1: car, x=+0.4407, y=-9.0924, d=9.1031, v=0.0534, corridor=0
O2: car, x=+8.8994, y=-0.1183, d=8.9002, v=0.0010, corridor=1
conflict bei beiden: value=0, known=0
```

`value=0, known=0` bedeutet hier „unbekannt“, während `value=0, known=1` „bekannt falsch“ bedeutet. Ein Modell muss diesen Vertrag im Training lernen. Padding, fehlende Bilder und unbekannte Feldwerte brauchen unterschiedliche Masken.

Die willkürliche ID `O1` ist kein ordinales Geometriefeature. Sie bleibt als Verweis zur Originalzeile erhalten, damit ein objektbezogener Ausgang wieder auf das richtige Objekt zeigt. Für zeitliche Verknüpfung die Track-ID-Zuordnung aus dem Manifest verwenden; sample-lokale `O1`-Nummern können zwischen Samples wechseln.

Mit einem Masked-Pooling- oder Deep-Sets-Encoder kann die Anzahl und Reihenfolge der Objekte variieren. Ein fest sortierter Vektor ist eine einfachere Baseline, benötigt aber eine dokumentierte Sortierung, Maximalzahl und Behandlung abgeschnittener Objekte. [Deep Sets](https://arxiv.org/abs/1703.06114)

### 4.3 Multimodaler Input: Bild/Video plus bestehende Messwerte

Vorgeschlagene Struktur für einen trainierbaren Fusionskopf:

```text
RGB-Bild oder kausaler Clip ── eingefrorener Encoder ── z_visual ──┐
                                                               ├─ Fusionskopf ─ Klassen / Scores
Objektmenge + Ego + Kontext ── kleiner Zustandsencoder ─ z_state ─┘
```

Für die Entwicklung kann das Dataset Videos beispielsweise als `[B,T,C,H,W]` organisieren. Der Modelladapter wandelt dies in die vom konkreten Encoder erwartete Achsenreihenfolge um; manche Pfade erwarten `[B,C,T,H,W]`. Framezahl, Ausschnitt, Normalisierung, Bildgröße und zeitliche Abstände gehören zum Checkpointvertrag. Die [V-JEPA-Demo](https://github.com/facebookresearch/vjepa2/blob/main/notebooks/vjepa2_demo.py) zeigt ausdrücklich gesondertes Preprocessing für die jeweiligen APIs.

Die gemessenen Objekte werden **neben** den Bildfeatures zugeführt. V-JEPA versteht nicht automatisch die heutigen JSON-Feldnamen, und ein unveränderter Bildencoder besitzt keinen Eingang für diese strukturierte Objektliste. Dafür ist der Fusionskopf da. Ein globales Bildembedding liefert außerdem noch keine verifizierte Zuordnung zwischen Bildregion und Track-ID.

### 4.4 Die wichtigste Datenlücke für Video-JEPA

Der aktuelle [`CameraBuffer`](../../src/scene_pipeline/io/camera.py) hält Bilder nur innerhalb von `camera_max_age_s`, im Profil 0,5 s. Der [`SampleWriter`](../../src/scene_pipeline/output/writer.py) exportiert ein einzelnes `camera.jpg`. `history_s=60` macht daraus keinen 60-s-Videopuffer: Die betrachtete `TrackHistory` speichert Geschwindigkeitsbeobachtungen, nicht alle Kameraframes oder vollständige Objektzustandsfolgen.

Für Video-Experimente braucht es deshalb:

1. einen separaten kausalen Bildringpuffer beziehungsweise erneuten Export aus dem Bag;
2. definierte Clipdauer und Abtastung gemäß Modellkonfiguration;
3. Frame-Quellzeiten, Zeitabstände, fehlende Frames und passende Objekt-/Egozustände;
4. getrennte Parameter für **historische Cliplänge** und **Frische des letzten Frames**;
5. nur Bilder bis zum Entscheidungszeitpunkt als Input.

Ein aktuelles Bild 16- oder 64-mal zu duplizieren erzeugt keine zeitliche Bewegungsinformation. Historische Frames dürfen älter sein als die aktuelle Frischegrenze, wenn sie bewusst Teil des Clips sind; der letzte relevante Zustand muss trotzdem aktuell bleiben.

### 4.5 Zusätzlicher Bedarf für aktionskonditionierte Weltmodelle

Für einen Fahr-Weltmodellversuch werden zeitlich zusammenhängende Tupel benötigt:

```text
(observation_t, action_t, observation_t+1)
```

Der Aktionsvertrag kann beispielsweise Steuern/Bremsen/Beschleunigen oder eine definierte Ego-Trajektorie sein. **Beobachtete Geschwindigkeit ist nicht automatisch eine Steueraktion.** Das aktuelle Sample enthält weder einen vollständigen synchronisierten Steuerverlauf noch automatisch die vom Modell erwartete Navigationsinstruktion.

`EgoMotion` bietet bereits Pose und Geschwindigkeit, aber keine universell fertige Beschleunigungs-/Steueraktionsschnittstelle. Weitere Bag-Kanäle müssten identifiziert oder kausale Ableitungen mit konsistenten Frames und Qualitätsangaben erstellt werden. Die aufgezeichnete geplante Ego-Trajektorie ist von der tatsächlich gefahrenen Zukunft zu unterscheiden.

Zukunftsposen dürfen für Trainingsziele verwendet werden, aber nicht unbemerkt in den Input gelangen. Ein Ground-Truth-Zukunftsbild als Planungsziel ist ein Oracle-Experiment und muss als solches gekennzeichnet werden. Gerade der [AD-E2E-JEPA-Vergleich](https://arxiv.org/html/2609.34085v1) verlangt diese Unterscheidung.

## 5. Wie eine Antwort aussehen würde

### 5.1 Reiner Encoder: noch keine fachliche Antwort

Schematisch:

```text
patch_features: FloatTensor[B, N_tokens, D]
pooled_features: FloatTensor[B, D]
```

Die Werte enthalten gelernte Repräsentationen. Sie sind weder eine Meterkarte noch unmittelbar `WAIT` oder `LOCAL_OBSTRUCTION_LIKELY`. Sprachliche Antworten erfordern eine zusätzliche Sprachschnittstelle; für eine schnelle klassifizierende Policy ist sie nicht notwendig.

### 5.2 Trainierter Kopf: kurze numerische Entscheidung

Für den bisherigen Aktionsraum sind mehrere Köpfe möglich:

```text
scene_logits: 4 Werte für die vorhandenen Szeneninterpretationen
action_logits: 9 Werte für die vorhandenen Empfehlungen
check_logits: mehrere unabhängig bewertete benötigte Checks
optional object_scores: ein Wert pro realem Objekt
```

Die Labels werden einmal im Modellvertrag definiert. Das Netz erzeugt die Werte in festen Ausgabekanälen statt jeden Buchstaben eines JSONs einzeln zu generieren. Ein Serializer kann daraus einen festen Datensatz erstellen.

**Illustratives Formatbeispiel, keine Modellmessung und keine Aussage über die Beispielszene:**

```json
{
  "scene_interpretation": "UNKNOWN",
  "recommendation": "ABSTAIN",
  "required_checks": ["CHECK_SIGNAL_ASSOCIATION", "CHECK_STOPPING_CAUSE"],
  "score": 0.73,
  "needs_system2": true
}
```

Dieses Format ist ein neuer Entwurf, nicht das bereits gültige siebenfeldrige Antwortschema. Der `score` wäre ohne Kalibrierung nur ein Modellwert, keine 73-prozentige Sicherheitsgarantie. Die Routingentscheidung muss zusätzlich harte Datenqualitätsbedingungen berücksichtigen.

`supporting_object_ids` brauchen einen trainierten objektbezogenen Ausgang oder eine ausdrücklich regelbasierte Ableitung aus bekannten Features. Aufmerksamkeitsgewichte allein sind keine nachgewiesene Erklärung. Eine automatisch formulierte Erklärung muss als programmgenerierte Evidenzbeschreibung von einer Modellbegründung unterschieden werden.

**Praktischer erster Zielvertrag:** zunächst die vier bestehenden Szeneninterpretationen vorhersagen und prüfen, ob Bild-/Videofeatures lokale Blockade von gewöhnlichem Warten unterscheiden helfen. Ein neunfacher Manöverkopf kann anschließend folgen, sobald passende Labels und ausreichende Spur-/Rechtsinformationen vorliegen.

### 5.3 Fahrplanner: Trajektorie statt Satz

Ein direkter Driving-Ansatz kann beispielsweise liefern:

```text
trajectory_candidates: FloatTensor[K, H, 3]  # x, y, heading
candidate_scores: FloatTensor[K]
selected_trajectory: FloatTensor[H, 3]
```

Das ist eine repräsentative Schnittstelle, kein einheitliches API aller Paper. Zeitabstände, Referenzrahmen und Fahrzeugmodell müssen eindeutig sein. Ein Serializer könnte sie visualisieren; der vorhandene Planner muss die Trajektorie trotzdem prüfen. Das ist erheblich mehr Integration als die Ausgabe einer abstrakten Empfehlung.

## 6. Drei Integrationswege

### Weg A — schneller Klassifikator auf den bisherigen Fakten

```text
ScenePipeline → SampleData → FeatureBuilder → kleiner Klassifikator → feste Ausgabe
```

Das ist die kostengünstigste wissenschaftliche Baseline. Der bestehende ROS-Reader, die Geometrie, Objektselektion und Samples bleiben nutzbar. Es werden keine Textprompts benötigt. Das Bild fehlt bewusst als Kontrollbedingung.

Neue Arbeit: Featurevertrag, Umgang mit unbekannten Werten, Trainings-/Testaufteilung, Annotationen, Modelltraining, Kalibrierung und gemeinsame Evaluation. Das kann zeigen, ob die vorhandenen Geometriefelder schon fast die gesamte Entscheidung erklären oder ob der VLM zusätzliche Semantik beisteuert.

### Weg B — eingefrorener Encoder plus kleiner multimodaler Kopf

```text
Frontbild / Clip → DINOv3 oder V-JEPA ─┐
                                     ├→ trainierter Kopf → Szenenklasse / Kandidat
SampleData → numerische Features ─────┘
```

**Das ist der empfohlene multimodale Einstieg.** Vortrainierte Repräsentationen verwenden, zunächst nur den kleinen Kopf trainieren. Erst wenn der Datensatz und die Evaluation tragen, Teile des Backbones mittrainieren. Damit wird keine neue JEPA-Vortrainierung auf Millionen Videostunden vorausgesetzt.

Für einen fairen Versuch drei Bedingungen vergleichen: numerische Fakten allein; Fakten plus leichtem Einzelbildencoder; Fakten plus zeitlichem JEPA-Encoder. Ein positiver Videoeffekt muss den zusätzlichen Daten- und Rechenaufwand rechtfertigen. Ein größerer Encoder allein ist noch kein Beleg für ein besseres System.

### Weg C — vollständiges Driving-Weltmodell oder direkter Planner

```text
modellkonforme Sensorhistorie + Ego-/Routenstatus
    → Driving-Modell → Kandidatentrajektorien → Bewertung / Planner-Anbindung
```

Dieser Weg wird sinnvoll, wenn die Forschungsfrage tatsächlich **Fahrtrajektorien und prädiktive latente Planung** untersuchen soll. Für eine Arbeit über kompakte Szenenkommunikation an einen semantischen Berater verschiebt er den Schwerpunkt stark. Die publizierten Driving-Gewichte sparen Vortraining, ersetzen aber nicht Sensor-, Fahrzeug- und Domänenanpassung.

### Grobe Aufwandsschätzung

**Eigene Planungsschätzung, keine aus den Papern gemessene Größe.** Annahmen: eine mit PyTorch vertraute Person, funktionierende Entwicklungsumgebung, vorhandene Datenzugänge und beschränkter Offline-Prototyp. Annotation, verlässliche Qualität und Live-Fahrzeugfreigabe sind damit nicht abgegolten.

| Variante | Technischer Prototyp | Größte Arbeit danach |
|---|---|---|
| Faktenklassifikator | eher einige Arbeitstage | belastbare Labels, ausreichende Szenenvielfalt und Evaluation |
| Einzelbildencoder plus Fusionskopf | etwa 1–3 Wochen | passende Labels, visuelle Domäne und Kalibrierung |
| Video-JEPA plus Fusionskopf | etwa 2–4 Wochen | Clip-/Trackingexport, Synchronisation, zeitlicher Vergleich und Datenmenge |
| publizierten Fahrplanner auf Referenzdatensatz reproduzieren | mehrere Wochen, abhängig von Umgebung und Datenzugang | anschließend erst Übertragung auf die eigenen ROS-Aufzeichnungen |
| Weltmodell für eigene Fahrzeugaktionen beziehungsweise vollständige Live-Integration | mehrere Wochen bis Monate oder mehr | Aktionsdaten, Planungskosten, Domänentransfer und Closed-loop-Validierung |

Die Daten- und Evaluationsarbeit kann alle genannten technischen Zeiten übersteigen. Ein neuer Classifier ist ohne passende Labels keine sofort nutzbare Policy.

## 7. Wo die vorhandene Software angepasst werden müsste

Die folgenden Schnittstellen sind **Entwürfe**, keine bereits vorhandenen Klassen:

```python
decision_input = feature_builder.build(sample.data, sample.image_jpeg)
prediction = system_one.predict(decision_input)
decision = decision_adapter.to_result(prediction, sample.sample_id)
```

| Bereich | Weiterverwenden | Erforderliche Ergänzung |
|---|---|---|
| Extraktion / Selektion | `ScenePipeline`, `EgoPathAnalyzer`, `SampleData` | zunächst keine fachliche Neuberechnung; optional neue Clip- und Zustandssequenzexports |
| Modelleingang | gültige Messwerte und Qualitätsmetadaten | typisierter `DecisionInput` mit Tensoren, Masken, IDs, Zeitstempeln und Version des Featurevertrags |
| Modellbackend | genereller Lifecycle-Gedanke des `ModelRunner` | `load/predict/unload` für einen numerischen Backendpfad |
| Ausgabe | vorhandene Aktions-/Interpretationsnamen, IDs und Prüfregeln | typisiertes Ergebnis und deterministische Schemaabbildung |
| Evaluation | manuelle Annotationen und Schema-/ID-Prüfung | gemeinsame Qualitätsmetriken sowie Routing-, Kalibrierungs- und Latenzmessung |
| Darstellung | vorhandene Szeneplots und Kameraansicht | Klassenscores, Routingentscheidung und gegebenenfalls Trajektorien als zusätzliche Ansichten |

Die bestehende [`ModelSession`](../../src/llm_pipeline/types.py) erwartet `PreparedPrompt` und liefert Textchunks. Sie ist deshalb nicht die natürliche API für Video-, Objekt- und Zustandstensoren. Der neue Kopf sollte nicht erst wieder numerische Daten aus einem langen Prompt zurückparsen. Ein gemeinsamer Ergebnisadapter kann die bestehenden Auswertungswerkzeuge trotzdem weiterverwenden.

Der bisherige Systemprompt wird durch einen **gelernten Aufgaben- und Featurevertrag** ersetzt. Neue Klassen, Regeln oder Eingangsgrößen lassen sich dann nicht allein durch Umformulieren einer Instruktion hinzufügen; der Kopf muss sie bereits kennen oder entsprechend angepasst und erneut validiert werden. Diese geringere Flexibilität ist Teil des Vergleichs zum VLM.

Soll das aktuelle siebenfeldrige JSON-Schema erhalten bleiben, müssen alle Felder auf nachvollziehbare Weise erzeugt werden. Eine vollständig feste Serialisierung vermeidet freie Enum-Schreibfehler, verbessert aber nicht automatisch die semantische Richtigkeit. Modellprädiktion, regelbasierte Checks und formatierte Erklärung sollten im Ergebnisprotokoll unterscheidbar bleiben.

## 8. Training: Was noch fehlt

Ein generischer Encoder weiß nicht, welches Verhalten in **diesem** Projekt erwünscht ist. Für den Kopf sind daher mindestens folgende Ziele zu definieren:

- die vier Szeneninterpretationen mit Expertenannotation;
- bei Bedarf akzeptable Manöverkandidaten, einschließlich `ABSTAIN`;
- welche bekannten Fakten und fehlenden Informationen die Bewertung tragen;
- optional objektbezogene Labels für einen trainierbaren ID-/Relevanzausgang;
- bei einem Planner: menschliche oder anderweitig geprüfte Zieltrajektorien und eine Aufgabenbewertung.

Die erste Recherche fand in der betrachteten kleinen Ergebnisgruppe noch Ground-Truth-Entwürfe. Diese Gruppe ist keine ausreichende Trainingsbasis. Die vorhandene Ereignisregel selektiert außerdem bereits Situationen mit stehenden Fahrzeugen: Ein daraus trainierter Kopf ist nicht ohne weiteres ein allgemeiner Fahrentscheider für beliebige Verkehrsszenen.

Die aktuelle `relevance.reasons`-Liste ist ein **berechnetes Eingabemerkmal**, kein fachliches Entscheidungslabel. Ebenso sind LLM-Antworten keine automatisch korrekten Teacher-Labels. Für Distillation zunächst die Teacher-Ausgaben prüfen und trainierte Students anschließend gegen unabhängige Annotationen evaluieren.

Szenengruppenweise aufteilen: ähnliche Ausschnitte derselben Fahrt oder derselben Blockadesituation nicht auf Training und Test verteilen. Bei einem Weltmodell dürfen spätere Frames als Ziel dienen, während der Eingabekontext kausal bleibt. Lernkurven mit wachsender Zahl unabhängiger Szenen sind aussagekräftiger als ein einzelner Trainingslauf auf wenigen Samples.

Für eine kleine Datenbasis sind eingefrorene Encoder und ein begrenzter Kopf eine sinnvolle **Versuchshypothese**. Ob die eingefrorenen Features die benötigten Begriffe abbilden, muss gemessen werden; die veröffentlichten allgemeinen Video-/Bildbenchmarks beantworten diese Fahrfrage nicht.

## 9. Kann System One die Inferenzzeit senken?

### 9.1 Warum eine direkte Policy schneller werden kann

Die heutige VLM-Verarbeitung berechnet Bildfeatures, verarbeitet einen langen Prompt und generiert viele Texttokens seriell. Ein direkter Kopf kann die komplette Entscheidung als kleinen festen Tensor liefern. Es entfallen insbesondere das wiederholte Decodieren von Feldnamen, Enum-Bezeichnern und Erklärungstext.

Das ist ein **plausibler Architekturvorteil**, noch kein gemessener Speedup für dieses Repository. Insbesondere kann ein Videoencoder mit vielen Frames und hoher Auflösung teuer sein. Modellgröße allein bestimmt die Latenz nicht; zeitliche und räumliche Tokenzahl, Preprocessing, Transfers und Hardware spielen ebenfalls hinein.

### 9.2 Was die Primärquellen zur Geschwindigkeit zeigen

| Quelle | Messung / Bedingung | Bedeutung für die Projektentscheidung |
|---|---|---|
| [DiffusionDrive v2](https://arxiv.org/html/2411.15139v2) | NAVSIM-Konfiguration: 45 FPS auf einer NVIDIA RTX 4090; camera-only nuScenes-Konfiguration: 8,2 FPS | konkrete Evidenz für schnelle direkte numerische Fahrplanung. Es sind unterschiedliche Sensor-/Modellkonfigurationen, keine 45-FPS-Garantie für ein einzelnes Frontbild. |
| [AD-E2E-JEPA, Tabelle 2 und Anhang](https://arxiv.org/html/2609.34085v1) | auf einer A100 80 GB: 0,8 s für 256 Kandidaten und acht Rolloutframes; mit 8192 Kandidaten 18,2 s | latente Planung kann erheblichen Aufwand behalten. Mehr Kandidaten verändern die Zeit deutlich; der hier verwendete Zielbildvertrag bleibt ein Oracle-Setup. |
| [DINO-WM-/JEPA-WM-Vergleich in derselben Studie](https://arxiv.org/html/2609.34085v1) | auf der 100-Szenen-Teilmenge etwa 91,8 beziehungsweise 101,0 s pro Szene | „keine Textgenerierung“ bedeutet nicht automatisch schnell, wenn eine große Suche im latenten Raum durchgeführt wird. |
| [LeWorldModel](https://arxiv.org/html/2603.19312v1) | Training und Planung auf einer L40S; iterative Kandidatensuche mit CEM in untersuchten Kontrollaufgaben | selbst das kleine Weltmodell braucht einen Planungsalgorithmus. Seine erfolgreiche Manipulations-/Navigationsauswertung ist kein eigener Fahr-Latenzbenchmark. |
| eigener Bild-/JEPA-Kopf | **noch keine Messung** | Encoderzeit, Fusionskopf und komplette Datenaufbereitung zuerst auf einer konkreten Zielhardware messen. |

Die ungefähr 28–58 s der historischen VLM-Teilmenge aus der ersten Recherche sind ein Ausgangsbefund. Ein fairer Vergleich verlangt dieselbe Entscheidungsaufgabe, gleiche Informationen und gemeinsame Qualitätsmetriken. Ein schneller Encoder ohne brauchbare Manöverausgabe löst diese Aufgabe noch nicht.

### 9.3 Zwei Systeme statt immer nur eines

Eine mögliche spätere Architektur:

```mermaid
flowchart LR
    A[Aktueller kausaler Zustand] --> B[Features und optional Bild-/Videoencoder]
    B --> C[Schneller trainierter Kopf]
    C --> D[Qualitäts- und Aktualitätsprüfung]
    D -->|hinreichende Evidenz| E[Manöverkandidat]
    D -->|unklar oder ausserhalb Trainingsbereich| F[Langsamer VLM-Berater]
    F --> E
    E --> G[Autoware: aktuelle Ausführbarkeitsprüfung]
```

Der Router sollte nicht nur den höchsten Softmaxwert betrachten. Dazu gehören Datenfrische, erforderliche unbekannte Fakten, bekannte Konflikte, Widersprüche, ein unabhängig geprüftes Kalibrierungsverfahren und Tests auf Verteilungsverschiebung. Ein unbekannter Spurstatus darf nicht durch eine selbstsichere Modellzahl verschwinden.

Eine andere Dual-System-Variante ist **hierarchische Konditionierung**: System 2 liefert selten ein begrenztes Ziel beziehungsweise einen semantischen Kontext; System 1 verarbeitet den aktuellen Zustand zusammen mit diesem Ziel wiederholt. Ein solcher schneller Kopf muss ausdrücklich auf diese Konditionierung trainiert sein. Beliebige Hidden States des heutigen Qwen/Gemma dürfen nicht ungeprüft als passende JEPA-Features verbunden werden. Diese Architektur entspricht eher dem Zusammenspiel von Verständnis und Aktionskopf in den Roboterbeispielen; ihre Integration wäre größer als die reine Eskalationskaskade.

Für eine **sequenzielle** Kaskade gilt vereinfacht:

```text
E[T] ≈ T_system1 + q × T_system2 + T_checks
q = Anteil der Fälle, die System 2 benötigen
```

Reines Rechenbeispiel, keine Messung: Bei 40 ms für System 1, 30 s für System 2 und `q=0.1` wären es ohne zusätzliche Checks im Mittel 3,04 s. Die eskalierten Fälle brauchen trotzdem ungefähr 30 s. Für `q≈1` entsteht praktisch kein Zeitgewinn. Gerade bei vielen unbekannten Spur-/Routenfeldern kann der Eskalationsanteil hoch bleiben.

Wenn das VLM jedes Ergebnis zwingend erläutern oder bestätigen muss, ist die vollständige Antwort weiterhin durch das VLM begrenzt. Parallele Ausführung liefert gegebenenfalls früher eine vorläufige Ausgabe, macht die spätere VLM-Antwort aber nicht kürzer und kann bei geteilter GPU Speicher und Bandbreite konkurrieren lassen.

### 9.4 Was gemessen werden muss

| Messgröße | Warum sie wichtig ist |
|---|---|
| Datenaufbereitung und CPU→GPU-Transfer | können bei kleinem Kopf einen relevanten Zeitanteil ausmachen |
| Encoderzeit, Kopfzeit, Serializerzeit | zeigt, ob wirklich der Textdecoder als Engpass entfällt |
| komplette gültige Entscheidung p50/p95 | gleiche Zielfunktion wie beim VLM-Vergleich |
| Qualitäts-/Fehlerraten und akzeptierte Empfehlungen | Speedup darf nicht nur aus verlorener Aufgabenfähigkeit stammen |
| Eskalationsquote `q` und Routingfehler | bestimmt den realen Nutzen einer Kaskade |
| Peak-Memory und Warm-/Kaltstart | wichtig für kleine und große GPUs sowie zwei gleichzeitig residente Modelle |
| Alter der Beobachtung bei Antwortverfügbarkeit | eine schnelle alte Entscheidung kann für den Planner unbrauchbar sein |

Für CUDA-Messungen Warm-up und korrekte Synchronisation berücksichtigen. Zwischengespeicherte Embeddings sind ein eigener Versuchsmodus: Sie beschleunigen den Kopfvergleich auf demselben Clip, nicht die erstmalige Verarbeitung neuer Sensorbilder. Clipdauer und Datensammelzeit zusätzlich von reiner Modellzeit trennen; ein kausaler Ringpuffer muss nicht bei jeder Anfrage erst neu gefüllt werden.

## 10. Mac, Windows und die geeignete Laufzeitumgebung

Die untersuchten JEPA-/Driving-Repositories setzen überwiegend auf **PyTorch und CUDA**, nicht auf die heutigen MLX-Wrapper. Der V-JEPA-Code empfiehlt CUDA; das Drive-JEPA-Repository dokumentiert eine eigene Python-3.9-/PyTorch-2.1-/CUDA-12.1-Umgebung. Diese Forschungsumgebung sollte separat von der aktuellen Python-/MLX-Umgebung des Projekts aufgebaut werden. [V-JEPA](https://github.com/facebookresearch/vjepa2), [Drive-JEPA](https://github.com/linhanwang/Drive-JEPA)

| Zielumgebung | Einordnung |
|---|---|
| bestehender Mac | numerische Baselines sind ein sinnvoller Einstieg; für den konkreten visuellen Backbone MPS-/CPU-Unterstützung und tatsächliche Laufzeit prüfen. Keine pauschale Zusage für alle CUDA-Referenzimplementierungen. |
| Windows mit NVIDIA-GPU | geeignete Möglichkeit, einen PyTorch-/CUDA-Backendpfad aufzubauen; natives Windows braucht trotzdem passende Abhängigkeiten |
| Windows mit WSL2 und NVIDIA-CUDA | für Linux-orientierte Forschungsrepos oft näher am Referenzworkflow; unterstützte Treiber, CUDA- und PyTorch-Versionen beachten |
| Linux mit NVIDIA-GPU | meist direkter Anschluss an die dokumentierten Forschungsumgebungen; das ersetzt keine Leistungs- und Speichermessung |

Die offizielle [PyTorch-Installation](https://pytorch.org/get-started/locally/) unterstützt Windows/CUDA; [Microsoft](https://learn.microsoft.com/en-us/windows/wsl/tutorials/gpu-compute) und [NVIDIA](https://developer.nvidia.com/cuda/wsl) dokumentieren GPU-Nutzung unter WSL. Diese Unterstützung ist kein Nachweis, dass jedes Driving-Repo unverändert unter Windows läuft.

**Windows selbst ist kein Beschleuniger.** Entscheidend sind GPU, verfügbarer Speicher, Precision, Operatorunterstützung und Runtime. Aus den genannten Parametermengen lässt sich die nötige VRAM-Menge nicht allein ableiten: historische Frames, Bildauflösung, Anzahl Kandidaten und Training gegenüber Inferenz verändern den Speicherbedarf stark. Vor einem Hardwarekauf zunächst den konkreten Kandidaten und dessen Minimalversuch auswählen.

## 11. Empfohlene Entscheidung und nächster Forschungsversuch

### Empfehlung A: den bisherigen Projektgegenstand erhalten

**Schneller, trainierter Szenen-/Manöverberater**, kein Ersatz des Autoware-Planners:

1. Szenenlabels manuell vervollständigen und unabhängige Fahrgruppen sammeln.
2. Numerischen Klassifikator auf denselben relevanten Fakten als Referenz aufbauen.
3. DINOv3-S/B als leichte Bildgegenprobe und V-JEPA 2.1-B als JEPA-Gegenprobe vergleichen.
4. Zuerst nur Fusionskopf trainieren und identische Informations-/Outputverträge verwenden.
5. Erst dann entscheiden, ob zeitliche Clips, größeres Backbone oder vorsichtige Student-Distillation benötigt werden.
6. System-2-Routing nur ergänzen, wenn die reine schnelle Policy und ihre Fehlergrenzen bekannt sind.

Damit lautet die Forschungsfrage beispielsweise:

> Can a lightweight policy combining predictive visual representations with structured driving observations match a local VLM's semantic maneuver recommendations at lower latency?

Als Unterfrage: Bringt der **prädiktiv vortrainierte Videoencoder** gegenüber einem normalen Bildencoder einen messbaren Mehrwert? Das ist wissenschaftlich sauberer, als jede kleine Bildpolicy nachträglich als JEPA-System zu bezeichnen.

### Empfehlung B: wenn Trajektorien ausdrücklich das neue Ziel sind

Dann ist **Drive-JEPA** wegen der dokumentierten Frontkamera-Eingabe ein sinnvoller erster Driving-Kandidat. Zunächst den veröffentlichten NAVSIM-Versuch reproduzieren, anschließend Sensor-/Ego-/Navigationsadapter für die eigenen Daten erstellen. WA-JEPA oder ein vollständiges zielkonditioniertes Weltmodell folgen erst, wenn zusätzliche Kamerahistorie und ein sauberer Ziel-/Aktionsvertrag vorhanden sind.

Ein Trajektorienmodell sollte gegen eine Trajektorienbaseline evaluiert werden; eine semantische Klassifikationspolicy gegen semantische Empfehlungen. Die beiden Ergebnisse nicht allein über „Millisekunden pro Antwort“ zu einer Rangliste vermischen.

## 12. Quellen, Reproduzierbarkeit und offene Punkte

Die Modelltabellen verlinken Originalpaper, offizielle Repositories und veröffentlichte Checkpoints. Neuere Driving-JEPA-Arbeiten sind teilweise Preprints; ihre Ergebnisse sind keine auf den eigenen Aufzeichnungen bestätigten Befunde. Vor einer Implementierung jeweils Modellrevision, Checkpoint, Config, Datenlizenz, Koordinatensystem und benötigte Sensoransichten festhalten.

**Lesereihenfolge:** V-JEPA 2.1 für die Features → offizielle V-JEPA-Inferenzdemo → Deep Sets für den numerischen Objektpfad → Drive-JEPA für konkrete Fahroutputs → AD-E2E-JEPA für Kosten und Grenzen latenter Planung. DINOv3 bleibt die wichtige leichte Kontrollbedingung.

Noch nicht nachgewiesen sind insbesondere:

- die Qualität eines schnellen Kopfes auf den eigenen Szenen;
- die notwendige Zahl unabhängiger annotierter Szenen;
- die Latenz und der Speicherbedarf auf der tatsächlich gewählten Hardware;
- ob zeitliche Video-JEPA-Features den Einzelbildpfad übertreffen;
- ein zuverlässiger Eskalationsschwellwert und der dadurch erreichbare mittlere Zeitgewinn;
- die Übertragbarkeit publizierter Driving-Checkpoints auf die Kameras und Fahrgeometrie dieses Projekts.

Die Forschungsrichtung ist damit technisch plausibel und konkret anschließbar. Der entscheidende Aufwand verschiebt sich jedoch von **Promptformulierung und Textdecoding** zu **Featurevertrag, gelernter Policy, Annotation und Validierung**.
