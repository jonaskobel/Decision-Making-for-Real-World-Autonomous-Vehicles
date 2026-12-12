# Conda-Umgebungen für Linux und Mac

Die Python-Abhängigkeiten werden in [pyproject.toml](../pyproject.toml) gepflegt.
Die beiden Conda-Dateien wählen Python 3.11 und die passenden Extras aus derselben
Datei aus. Eine zusätzliche, manuell gepflegte `requirements.txt` ist dafür nicht
nötig. Eine exportierte Paketliste kann später als plattformspezifischer
Versions-Snapshot dienen; die hier verwendeten Versionsbereiche sind kein Lockfile.

| Profil | Verwendung | Extras |
|---|---|---|
| [environment-linux-cuda.yml](../environment-linux-cuda.yml) | Linux x86_64, NVIDIA RTX 5080 | `cuda,video,notebook` |
| [environment-mac.yml](../environment-mac.yml) | Apple Silicon, macOS arm64 | `mac,video,notebook` |

`cuda` enthält PyTorch, Torchvision, Transformers, Accelerate und bitsandbytes.
`mac` enthält MLX und mlx-vlm. Plattformmarker verhindern, dass diese
hardwareabhängigen Pakete auf der jeweils anderen Plattform installiert werden.
Die Profile sind ausschließlich für die in der Tabelle genannten Plattformen
gedacht. Die Mac-Umgebung wurde auf dieser Linux-Maschine nicht getestet.

## Linux / RTX 5080

Alle Installationsbefehle im Repository-Verzeichnis ausführen:

```bash
conda env create -f environment-linux-cuda.yml
conda activate decision-making-rtx5080
python -m pip check
python -m scene_pipeline --help
python -m llm_pipeline --help
```

Die Umgebung heißt `decision-making-rtx5080`. Falls sie bereits eingerichtet ist,
genügt `conda activate decision-making-rtx5080`. Falls `conda activate` in einer
neuen Bash nicht verfügbar ist, zunächst die lokale Installation laden:

```bash
source /home/dellpro2/miniconda3/etc/profile.d/conda.sh
conda activate decision-making-rtx5080
```

Die Installation mit `-e` bindet die Arbeitskopie ein. Ein zusätzliches
`PYTHONPATH=src` ist für die Modulaufrufe nicht erforderlich. Bereits bestehende
Conda-Umgebungen werden durch dieses Setup nicht verändert. Nach Änderungen an
den Projektabhängigkeiten in dieser aktivierten Umgebung erneut installieren:

```bash
python -m pip install -e '.[cuda,video,notebook]'
```

GPU-Erkennung prüfen:

```bash
python -c 'import torch; print(torch.__version__, torch.version.cuda); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0))'
```

Die RTX 5080 braucht einen PyTorch/CUDA-Build mit Blackwell-Unterstützung
(`sm_120`). Für bitsandbytes enthalten die Linux-Builds ab CUDA 12.8 dieses
Ziel. Entscheidend ist die mit PyTorch gelieferte CUDA-Laufzeit;
`nvidia-smi` zeigt die vom Treiber unterstützte CUDA-Version.

Für Notebooks in VS Code den Python-Interpreter dieser Conda-Umgebung als
Kernel auswählen. `ipykernel`, `ipywidgets` und `pandas` werden mitinstalliert.

## Apple Silicon Mac

Auf einem Mac mit nativer arm64-Conda-Installation, aus dem Repository:

```bash
conda env create -f environment-mac.yml
conda activate decision-making-mac
python -m pip check
```

Ein gemeinsamer Codebestand mit getrennten Laufzeitabhängigkeiten genügt.
Zwei Repository-Kopien, Forks oder dauerhaft getrennte Plattform-Branches sind
dafür nicht erforderlich.

## Was mit dem aktuellen Code ausführbar ist

Die Datenpipeline, Prompt-Erzeugung, Validierung und Reviews verwenden die
gemeinsamen Basisabhängigkeiten und benötigen keine Modellgewichte. Beispiel
für eine lokale MCAP-Aufnahme; den Beispielpfad durch eine vorhandene Datei
ersetzen:

```bash
python -m scene_pipeline --bag /pfad/zur/aufnahme.mcap --output samples/lokaler_lauf
```

Die eingetragenen Szenenpfade in `scenes/scenes.yml` zeigen aktuell auf
`/Volumes/DRIVE-N-GO/...`. Für Linux müssen vorhandene Aufnahmen über `--bag`
oder über eine eigene Szenendatei mit `--scenes` angegeben werden. Dieses Setup
kopiert keine Aufnahmen und verändert keine Szenenpfade.

Prompt-Erzeugung für ein bereits exportiertes Sample:

```bash
python -m llm_pipeline prepare --config experiments/configs/baseline.yaml --samples /pfad/zum/sample
```

**Direkte CUDA-Wrapper sind verfügbar.** Die neue Konfiguration
`experiments/configs/baseline_rtx5080.yaml` verwendet explizite `_cuda`-Modell-IDs.
Checkpoints, Optionen, Grenzen und der getrennte Downloadablauf stehen unter
[RTX-5080-Modelle](RTX5080_MODELS.md). Modellgewichte wurden bei der Umsetzung
nicht heruntergeladen; echte Checkpoint-Inferenz ist noch nicht validiert.
Die ursprüngliche `baseline.yaml` und die IDs ohne `_cuda` verwenden weiterhin
MLX. `src/llm_pipeline/run_models.py` aktiviert Modellläufe standardmäßig;
für reine Prompt-Erzeugung dort `--prepare-only` verwenden.

Auf dem Mac brauchen die MLX-Adapter zusätzlich passende Modellgewichte. Die
Einrichtung lädt auf keiner Plattform Gewichte herunter. Python-Modellcode,
Prompts und Experiment-Konfigurationen wurden durch dieses Setup nicht geändert.

## Quellen

- [Python Packaging: dependencies und optional-dependencies](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#dependencies-and-requirements)
- [Conda: Umgebungen verwalten und pip verwenden](https://docs.conda.io/projects/conda/en/stable/user-guide/tasks/manage-environments.html)
- [PyTorch: plattformspezifische Installation](https://pytorch.org/get-started/locally/)
- [bitsandbytes 0.50.2: CUDA-Builds und sm_120](https://huggingface.co/docs/bitsandbytes/v0.50.2/en/installation)
- [MLX-VLM: Installation](https://github.com/Neywa-Labs/mlx-vlm#installation)

Geprüft am 28. November 2026. Aktuelle Tests der Linux-Umgebung stehen im
[Einrichtungsbericht](../agents/reports/CONDA-SETUP/validation.md).
