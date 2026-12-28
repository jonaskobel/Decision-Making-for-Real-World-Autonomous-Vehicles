# Zusätzliche große Modelle auf der RTX 5080

Die sechs zusätzlichen Modelle sind in der zentralen Registry eingetragen und
verwenden denselben Einstieg `python -m llm_pipeline` wie die bisherigen Modelle.
`LLMPipeline` und `ModelRunner` wählen den Ladeadapter anhand der Modell-ID.
GGUF-Sessions verwalten über `load`/`generate`/`unload` je einen kurzlebigen
lokalen llama.cpp-Prozess. YAML-Datentypen, Promptressourcen und Ausgabeformate
bleiben erhalten; auch direkte `LLMPipeline(config)`-Aufrufe kennen die neuen IDs.

GGUF bezeichnet das Dateiformat der Gewichte; CUDA bezeichnet die GPU-
Beschleunigung. Die verwendete llama.cpp-Laufzeit ist mit CUDA-Unterstützung
gebaut und lädt Modellteile auf die RTX 5080. Der bisherige PyTorch-/Transformers-
Lader verwendet andere Checkpoints und seine eigene bitsandbytes-Quantisierung.
Die ausgewählten UD-IQ4_XS-, Q4_K_S- und QAT-Q4_0-Dateien werden stattdessen
direkt mit llama.cpp geladen. `gguf_catalog.py` hält dafür Dateinamen,
Prüfsummen und Startprofile, während `cuda_catalog.py` die Angaben für den
bisherigen Transformers-Lader enthält. Beide sind über dieselbe zentrale
Pipeline registriert.

## Dateien der Erweiterung

| Datei | Aufgabe |
|---|---|
| `src/models/gguf_catalog.py` | Modelle, feste Revisionen, Dateien, Hashes und Startprofile |
| `src/models/download_large_models.py` | Download und Integritätsprüfung |
| `src/models/install_gguf_runtime.py` | isolierte CUDA-Laufzeit installieren oder bauen |
| `src/models/gguf_session.py` | Adapter für den vorhandenen Session-Vertrag |
| `src/llm_pipeline/inference/registry.py` | vorhandene Registry um sechs GGUF-Factories erweitert |
| `src/llm_pipeline/__main__.py` | normaler Einstieg; Modellauswahl und Sample-Limit für alle Backends |
| `experiments/configs/large_models_text.yaml` | alle sechs Modelle mit Text |
| `experiments/configs/large_models_image.yaml` | fünf Modelle mit Kamerabild |
| `experiments/configs/baseline_rtx5080_large.yaml` | fünf Bildmodelle mit Prompt und Generierungseinstellungen der bisherigen RTX-Baseline |
| `src/llm_pipeline/tests/test_large_models.py` | Verhalten und Fehlerfälle testen |
| `docs/LARGE_MODELS.md` | diese Bedienungsanleitung |
| `runs/large_models/.gitignore` | Gewichte, Runtime und Ergebnisse lokal halten |

## Modelle und Herkunft

Die Dateien und SHA-256-Prüfsummen wurden am 12.12.2026 über die Hub-API abgefragt.
`src/models/gguf_catalog.py` bindet alle Downloads an feste Commit-SHAs;
der [Metadatenbeleg](../agents/reports/LARGE-MODELS-20261212/hub-metadata.json)
enthält die Originalangaben. Insgesamt werden **107,68 GB** heruntergeladen,
einschließlich aller nötigen Shards und Bildkomponenten, ohne zusätzliche Drafter.

| Experiment-ID | Quantisierung | Repository |
|---|---|---|
| `qwen38_27b_gguf` | Unsloth UD-IQ4_XS | [Qwen3.8](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF) |
| `muse_glimmer30b_gguf` | Unsloth UD-Q4_K_XL | [Muse Glimmer](https://huggingface.co/unsloth/Muse-Glimmer-30B-GGUF) |
| `gemma4_26ba4b_gguf` | offizielles Google QAT Q4_0 | [Gemma](https://huggingface.co/google/gemma-4-26B-A4B-it-qat-q4_0-gguf) |
| `gpt_oss20b_gguf` | erhaltenes MXFP4 im GGUF-Container | [GPT-OSS](https://huggingface.co/ggml-org/gpt-oss-20b-GGUF) |
| `mistral_small32_24b_gguf` | Q4_K_S | [Mistral Small](https://huggingface.co/bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF) |
| `qwen4_35ba3b_gguf` | Unsloth UD-IQ4_XS | [Qwen 4](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) |

GPT-OSS bleibt text-only. Es wurde keine erneute Quantisierung durchgeführt.
Die Bezeichnungen meinen Quantisierungsklassen; nicht jeder Tensor besitzt
zwangsläufig dieselbe Bitbreite. Dateigröße und gesamter VRAM-Verbrauch sind
unterschiedliche Größen.

## Umgebung und explizite Downloads

Aus dem Repository-Root in der vorhandenen Umgebung:

```bash
source /home/dellpro2/miniconda3/etc/profile.d/conda.sh
conda activate decision-making-rtx5080
export PYTHONPATH="$PWD/src"
export HF_HOME="$PWD/runs/large_models/hf"
export HF_XET_CACHE="$PWD/runs/large_models/xet"

# Vorschau, ohne Netzwerkzugriff:
python -m models.download_large_models

# Explizit herunterladen und alle SHA-256-Prüfsummen prüfen:
python -m models.download_large_models --execute

# Vorhandene Dateien offline erneut vollständig prüfen:
python -m models.download_large_models --verify-only
```

`--models qwen38_27b_gguf gpt_oss20b_gguf` wählt eine Teilmenge. Hugging Face
setzt unvollständige Downloads fort. Dateien liegen revisionsgetrennt unter
`runs/large_models/weights/`; `GGUF_ROOT` kann diesen Stamm überschreiben und
muss bei Download und Inferenz gleich gesetzt sein. `download.json` wird erst
geschrieben, wenn alle Dateien erfolgreich gegen die gepinnten Hashes geprüft
wurden. Inferenz prüft Dateigröße, Format und Änderungen seit dieser Prüfung.
Geänderte Dateien erfordern erneut `--verify-only`.

## Isolierte Laufzeit

Der verwendete Stand ist llama.cpp **b13171**, Quellcommit
`88405c1afe4557e6e90e078650d94d61a3a568aa`, CUDA 12.8 und Architektur SM 120.
Offizielle Binärarchive sind mit den GitHub-Asset-Prüfsummen gepinnt. Deren glibc
ist auf diesem Dell jedoch zu neu; der Installer fällt dann automatisch auf
einen lokalen Build desselben Standes zurück. Direkt als Quellbuild:

```bash
python -m models.install_gguf_runtime --execute --source
```

Der Build liegt unter `runs/large_models/runtime/b13171/`. Er benötigt CMake,
einen C++-Compiler und `/usr/local/cuda-12.8/bin/nvcc`. `GGUF_CUDA_ROOT` kann den
Toolkitpfad ändern. Systembibliotheken und die bestehende Conda-Umgebung werden
nicht verändert. `LLAMA_SERVER` erlaubt alternativ einen ausdrücklich gewählten
kompatiblen Serverpfad. Die echte Versionsausgabe wird in den Ergebnissen erfasst.
Die Zusatzendpunkte zur Tokenzählung sind Bestandteil des gepinnten Builds.

## Vorbereiten und ausführen

Für Text plus Frontkamerabild mit demselben Prompt und denselben Generierungs-
und Bildgrößen-Einstellungen wie `baseline_rtx5080.yaml` gibt es
[`baseline_rtx5080_large.yaml`](../experiments/configs/baseline_rtx5080_large.yaml).
Enthalten sind Qwen3.8, Muse Glimmer, Gemma 26B-A4B, Mistral Small 3.2 und Qwen4
in den bereits heruntergeladenen GGUF-Varianten. GPT-OSS ist text-only und fehlt
daher in diesem Bildversuch. Dieses Profil verwendet 8192 Eingabe- und maximal
2000 Ausgabetokens sowie 1024 Pixel Bildkantenlänge; die beiden ursprünglichen
`large_models_*`-Profile verwenden die kleineren Budgets für erste Kurzversuche.
Quantisierung und Backend unterscheiden sich von der Transformers-Baseline und
bleiben in den Ergebnis-Metadaten erkennbar.

Die neuen YAMLs verwenden das bestehende Schema. Quantisierung und Platzierung
kommen aus dem Katalog; CUDA-spezifische Überschreibungen werden bei GGUF-IDs
mit einer Fehlermeldung abgewiesen. Das gespeicherte `metadata.load.quantization`
nennt die tatsächliche Quantisierung. Das generische Modellfeld `quantization`
bleibt in diesen YAMLs ungesetzt und bedeutet keine Umquantisierung.

```bash
SAMPLE="samples/samples_text_only/20261118T185102_698286Z_1bbc272a/countscen1.9/sample_9bc48ae3cab82a64"

# Große Bildmodelle mit den Einstellungen der bisherigen RTX-Baseline:
python -m llm_pipeline run \
  --config experiments/configs/baseline_rtx5080_large.yaml --samples "$SAMPLE"

# Nur vorhandene Prompts/Reviews erzeugen; keine Modelle laden:
python -m llm_pipeline prepare \
  --config experiments/configs/large_models_text.yaml --samples "$SAMPLE"

# Ein kurzer Textversuch mit einem Modell:
python -m llm_pipeline run \
  --config experiments/configs/large_models_text.yaml --samples "$SAMPLE" \
  --models qwen38_27b_gguf --limit 1

# Ein Versuch mit Frontkamerabild:
python -m llm_pipeline run \
  --config experiments/configs/large_models_image.yaml --samples "$SAMPLE" \
  --models gemma4_26ba4b_gguf --limit 1
```

Ohne `--models` werden alle in der jeweiligen YAML enthaltenen Modelle
nacheinander ausgeführt. GPT-OSS ist nur im Text-YAML enthalten. `--samples`
akzeptiert wie die vorhandene CLI mehrere Sample-/Szenenordner; `--limit`
begrenzt die entdeckten Samples vor der Ausführung. Ergebnisse, Reviews und
`completed.json` entstehen im unveränderten Schema unter `sample_.../llm_runs/`.
Neue Run-IDs erhalten bestehende Ergebnisse. Bei Modellfehlern liefert die CLI
Exitcode 1, Details bleiben in Ergebnisdateien und Serverlogs erhalten.

Für Notebooks wird wie bei den bisherigen Modellen direkt die Pipeline erzeugt:

```python
from llm_pipeline import LLMPipeline, load_config

pipeline = LLMPipeline(load_config("experiments/configs/large_models_text.yaml"))
```

Der zwischenzeitlich zusätzliche Starter `run_large_models.py` wurde entfernt.
Auch `validate` und `review` verwenden weiterhin die normale CLI.

## Eingaben, Platzierung und Messgrenzen

- Ein Modell und eine Anfrage gleichzeitig, 3072 Eingabetokens plus maximal
  512 Ausgabetokens in den Beispielkonfigurationen. Bilder werden proportional
  auf höchstens 768 Pixel Kantenlänge verkleinert und als RGB übergeben.
- Die Session zählt mit `/v1/chat/completions/input_tokens` die tatsächlich
  expandierten Text- und Bildtokens vor der Generierung. Überlange Eingaben
  werden abgewiesen; Context Shift ist deaktiviert.
- Gespeicherte Systemanweisungen erhalten die Systemrolle; der restliche
  Szeneninhalt bleibt erhalten. Bei ausgeschaltetem Thinking begrenzt das
  einfache Aktionsschema die Dekodierung auf die erlaubten JSON-Antworten,
  wie beim vorhandenen CUDA-Adapter. Muse und GPT-OSS erhalten dabei ihre
  nativen Empfänger-/Kanalpräfixe; der Serverparser gibt nur den Antwortinhalt
  zurück. Allgemeine Schemas und Thinking verwenden das native JSON-Schema-
  Verfahren. Die normale Pipeline validiert das unveränderte Endergebnis.
- Der eigene lokale Server nutzt 127.0.0.1, einen zufälligen Port und einen
  Session-Schlüssel. Kein externer Dienst erhält Szenen oder Bilder. Die Session
  beendet ausschließlich ihren eigenen Prozess, auch bei Modellfehlern.
- Auto-Fit darf CPU-Speicher verwenden und lässt 1024 MiB GPU-Reserve. Muse
  und Qwen 4 verarbeiten die Bildkomponente ausdrücklich auf CPU. Die große
  Eingabe-Embedding-Tabelle von Qwen 4 hält bereits der Runtime-Standard auf
  CPU. Weitere tatsächliche Auslagerung
  hängt von der freien GPU-Kapazität ab und wird im Serverlog festgehalten.
  Manuelle Tensor-Overrides würden in diesem Runtime-Stand Auto-Fit verhindern.
- Bei der Einrichtung belegte ein bestehender CARLA-Prozess etwa 4,9 GB VRAM.
  Er wird nicht beendet. Messungen mit dieser Belegung sind keine Messungen
  einer exklusiv verfügbaren RTX 5080. CPU-/GPU-Platzierung muss bei Vergleichen
  berücksichtigt werden.
- `metadata` hält Backend, Revision, Quantisierung, Laufzeitversion,
  Platzierungsprotokoll, Tokenverbrauch, Finish Reason und ggf. Reasoning fest.
  Nur der finale Antworttext wird als normale Modellantwort gespeichert.
- Ein kurzer erfolgreicher Lauf belegt Integration und Format, keine fachliche
  Empfehlungsqualität oder sichere Manöverplanung.

Die ursprünglichen Modellprüfungen stehen im
[Validierungsbericht](../agents/reports/LARGE-MODELS-20261212/validation.md).
Die anschließende Zusammenführung des Einstiegs und ihre Prüfungen sind im
[Integrationsabschluss](../agents/reports/LARGE-MODELS-ENTRY-20261212/closure.md)
festgehalten.
