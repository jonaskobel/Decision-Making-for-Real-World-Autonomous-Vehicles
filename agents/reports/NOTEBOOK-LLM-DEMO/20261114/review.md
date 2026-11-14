# Review: NOTEBOOK-LLM-DEMO

Reviewer: `timeline_review`; Datum: 14.11.2026.
Basis: `dev/dev_demo2.ipynb` und `dev/dev_demo3.ipynb` gegen die unmittelbaren
Snapshots `/private/tmp/dev_demo{2,3}_before_llm_demo.ipynb`.
Geprüfter Diff: neue `llm-demo-*`-Zellen und zwei angepasste Sätze in
`downstream-method`. Keine Produktivdateien oder Tests durch den Reviewer verändert.

## Ergebnis

Keine relevanten offenen Implementierungsfindings im geprüften Umfang. Die neun
kurzen Codezellen rufen die vorhandenen Klassen in der richtigen Reihenfolge auf.
`ModelRunner.run()` liefert Lifecycle-Daten; der Callback liefert das tatsächliche
`ModelResult`. Der nach `ExperimentWriter.prepare()` zurückgegebene eingefrorene
Prompt wird anschließend für Inferenz, Validierung und Speicherung verwendet.

## Tatsächliche Prüfungen

- Gelesen: konkrete Notebook-Zellen sowie `SampleWriter`, `SampleLoader`,
  `PromptBuilder`, `ModelRunner`, `ExperimentWriter`, `compare_output`,
  `ReviewExporter`, Konfigurations-/Datentypen und regulärer `LLMPipeline.run()`.
- Beide neuen Codeabschnitte kompiliert. Alle bisherigen Zellen außer der
  ausdrücklich angepassten `downstream-method` bleiben vollständig erhalten;
  die obersten Notebook-Metadaten sind gleich.
- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
  /private/tmp/notebook_llm_demo_independent_review.py`: erfolgreich. Die exakten
  neuen Zellen wurden mit echten exportierten Szenendaten in einem temporären
  Ausgabeziel durchlaufen. Nur ein absichtlich fehlschlagender Modell-Lader wurde
  injiziert, ohne Modelltext zu erfinden. Geprüft sind Export/Reload, Prompt-
  und Bild-Snapshot-Hashes, Callback-Ergebnis, Entladen nach Ladefehler,
  `output_schema_valid=false`, Draft-Ground-Truth, `metrics=null`, gespeicherter
  Fehler und `finished_with_errors` sowie sichtbarer Fehlerstatus im letzten Print.
- Nach dem tatsächlichen Inferenzlauf die Artefakte aus `execution.json` gelesen:
  `response.txt`, `result.json.raw_text` und aufgezeichneter Rohtext sind exakt
  identisch. Die SHA-256-Werte von gespeichertem Prompt und Kamerasnapshot stimmen
  mit der gespeicherten Provenienz überein. Review und Abschlussmarker sind vorhanden.
- Der tatsächliche finale Stream-Output beider Notebooks entspricht exakt
  Statuszeile plus unverändertem `ModelResult.raw_text`. Keine nachträgliche
  Reparatur oder ersetzte Modellantwort.

## Tatsächlich beobachtetes Modellresultat

Der vom Hauptagenten ausgeführte gecachte Offline-Lauf verwendet
`mlx-community/Qwen3.5-9B-MLX-4bit`; technische Generation erfolgreich,
31.697 s Generation und 18.120 s Laden. Der Reviewer hat keine zweite Inferenz
angestoßen, sondern deren gespeicherte Originalartefakte unabhängig geprüft.

Die Antwort ist **nicht schemakonform**: `CHECK_STOP_CAUSE` erscheint, obwohl
`CHECK_STOPPING_CAUSE` verlangt wird. Dieser tatsächliche Modellfehler bleibt
im Rohtext und in `validation.json` sichtbar; die letzte Notebook-Zelle druckt
`Schema valid: False`. Der technische Abschlussstatus `finished` behauptet keine
fachliche Korrektheit. Ground Truth bleibt `draft`, Qualitätsmetriken bleiben
`null`; die Demo führt kein Fahrmanöver aus.

## Grenzen

Die Prüfung umfasst die konkreten kurzen Zellen, den Fehlerpfad und die
Originalartefakte eines echten Modellergebnisses. Sie bewertet keine semantische
Richtigkeit der Manöverempfehlung und keine allgemeine Modellqualität.
