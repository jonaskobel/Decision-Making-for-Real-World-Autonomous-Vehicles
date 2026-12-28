# Aktionsqualität und Inferenzzeit

Stand 13.12.2026. Nur gespeicherte Text-plus-Bild-Läufe, dieselben 189 Samples wie in der Vergleichstabelle. Es wurden keine Modelle geladen oder laufenden Prozesse geändert.

- `action_accuracy_latency.png/.pdf/.svg`: kombinierte Übersicht mit vier Panels.
- `wait`, `continue_route`, `stop`, `consider_passing_left`: vier Einzelplots, jeweils PNG/PDF/SVG, mit vollständiger Legende.
- `plot_statistics.csv`: Trefferquote, Mittelwert, Median, Quartile, Minimum und Maximum je Modell und Referenzaktion.
- `inference_times.csv`: alle 17.010 zugehörigen Request-Laufzeiten.
- `plot_data.json`: eingefrorene Messdaten und Metadaten der Legende.
- `prepare_data.py` liest nur gespeicherte Ergebnisse und Header lokaler Gewichtedateien.
- `render_comparison.py` erzeugt die Abbildungen aus `plot_data.json` ohne Gewichte oder GPUs.

## Darstellung

Y ist der Anteil richtig erkannter Fälle innerhalb der jeweiligen manuellen Referenzklasse (Recall). Auf X stehen ausschließlich die Laufzeiten der Anfragen dieser Klasse. Symbol = arithmetisches Mittel; horizontale Box = 25.–75. Perzentil; Mittelstrich = Median; äußere Whisker = tatsächliches Minimum und Maximum. Die X-Achse ist logarithmisch. Verschiedene Modelle werden nicht mit Linien verbunden und Y-Werte werden nicht zur optischen Trennung verschoben.

Die 189 Samples umfassen 132 WAIT-, 50 CONTINUE_ROUTE- und 7 STOP-Referenzen. Jede Anfrage wurde fünfmal mit Seed 42 wiederholt; die Entscheidungen sind je Modell/Sample identisch. Diese Wiederholungen sind zusätzliche Zeitmessungen, keine fünf unabhängigen Referenzfälle. Die Accuracy zählt jeden Sample effektiv einmal. Ungültige Antworten zählen nicht als korrekte Referenztreffer. Ein LLaVA-Sample ist in allen fünf Wiederholungen ungültig; seine kurzen Fehlaufrufe gehören zur gemessenen Request-Dauer und sind in der Fußnote gekennzeichnet. Die Zeit umfasst Bildverarbeitung und Generierung, ohne Modellladen.

Das vierte Panel CONSIDER_PASSING_LEFT bleibt ohne Modellpunkte: Im Gesamtdatensatz existieren 33 entsprechende Referenzen, aber keiner dieser Fälle ist bereits für alle 18 Modelle im ausgewählten Text-plus-Bild-Vergleich berechnet. Die großen Modelle haben sie noch nicht erreicht. Bei den kleineren Modellen ist bisher nur ein Passing-Sample im Bildlauf vorhanden; im separaten Text-only-Lauf sind es 33. Auf Nutzerwunsch werden diese Modalitäten und Stichproben nicht gemischt. Keine Daten werden als 0% oder als fehlende Ground Truth umgedeutet.

## Legende und Modellgrößen

Ein eigenes Symbol identifiziert jedes der 18 Modelle. Angegeben sind Name, gespeicherte Parameter (B = Milliarden, einschließlich Bildmodule), tatsächliche Quantisierung und zusätzliche Einstellungen aus den gespeicherten Load-/Request-Metadaten. Größen wurden aus lokalen Safetensors- und GGUF-Tensorheadern gezählt; keine Gewichte wurden zur Inferenz geladen. Die Zahlen sind gespeicherte Skalare inklusive eventuell nicht trainierbarer Komponenten, keine Zahl gleichzeitig aktiver MoE-Parameter. Daher unterscheidet sich etwa E4B von der gespeicherten Gesamtgröße.

Qwen4-35B-A3B hat zusätzlich eine große `per_layer_token_embd.weight`-Tabelle mit 20,480458752 Milliarden Elementen in der zweiten GGUF-Datei; einschließlich Hauptmodell und Bildprojektor zählen die Dateien 56,823261808 Milliarden gespeicherte Skalare. Modellname und A3B-Bezeichnung bleiben erhalten. Diese Zusatzkomponente wird explizit genannt.

NF4 nutzt Double Quantization (DQ); Bildmodule und LM-Head sind von der NF4-Konvertierung ausgenommen und laufen in BF16. CUDA-Modelle verwenden SDPA und die vorhandene endliche Auswahl aus fünf JSON-Antworten. MiniCPM-V 4.6 läuft ohne 4-Bit-Konvertierung in BF16, mit 16x-Downsampling. InternVL hat den gespeicherten Think-Prefill. GGUF-Modelle nutzen JSON-Schema und Auto-Fit für GPU-/CPU-Platzierung; Muse und Qwen4 berechnen den Bildprojektor auf der CPU. Muse nutzt zusätzlich den gespeicherten Final-Prefill. Backend, Quantisierung und CPU-Auslagerung unterscheiden sich; dies ist ein Vergleich der tatsächlich getesteten Modellkonfigurationen.

Der Stil ist an die bereitgestellte Referenz angelehnt: weißer Hintergrund, dezente horizontale Rasterlinien, Sans-Serif-Schrift, Teal-/Rosa-/Violett-Töne. Keine OpenAI-Markenkennzeichnung oder Aussage einer offiziellen OpenAI-Grafik.

## Reproduzieren und prüfen

```bash
# Im Projektroot, Python mit NumPy und Matplotlib:
python figures/model_comparison_20261213/render_comparison.py
# Optional Messdaten erneut aus den eingefrorenen Sample-IDs lesen:
python figures/model_comparison_20261213/prepare_data.py
```

Ausgeführt: beide obigen Befehle mit der vorhandenen Python-Umgebung `cr37` (Matplotlib 3.11.0, kein Installieren erforderlich). Zusätzlich wurden alle 54 Trefferquoten gegen `action_recall.json`, die Mean-Werte gegen `metrics.json`, sowie die Minima/Maxima und Quartilreihenfolgen gegen Rohdaten geprüft. Die 15 Grafikdateien wurden auf Existenz und Dateiformat geprüft. Kombinationsgrafik und STOP-Einzelplot wurden visuell kontrolliert; Legenden liegen vollständig innerhalb der Seiten und überlappen die Plot-Titel nicht.
