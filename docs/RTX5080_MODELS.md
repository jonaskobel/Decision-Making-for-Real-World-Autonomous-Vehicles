# Direct CUDA VLMs on the RTX 5080

The RTX experiment is `experiments/configs/baseline_rtx5080.yaml`. It retains the
four prompt variants from `baseline.yaml` and selects direct PyTorch/Transformers
wrappers. Existing `qwen35_9b` and `gemma4_12b` IDs still select the original MLX
wrappers; CUDA IDs end in `_cuda`. There is no Ollama service or HTTP adapter.

No model weights were downloaded during implementation. All inference entries
default to `local_files_only: true`. Imports, configuration loading, preparation
and the download dry run do not fetch models. Real inference, accuracy, latency
and peak VRAM must be checked after downloading. Generation currently yields one
completed answer through the existing iterator interface, rather than live chunks.

## Checkpoints and precision

`src/models/cuda_catalog.py` contains exact pinned commit SHAs. The YAML also lists
them explicitly. Revisions were verified using public Hub metadata on 2026-11-29.

| Experiment ID | Official checkpoint | Loading precision | Source weights GB |
|---|---|---|---:|
| `qwen35_08b_cuda` (optional) | `Qwen/Qwen3.5-0.8B` | BNB int8 | 1.75 |
| `qwen35_2b_cuda` | `Qwen/Qwen3.5-2B` | BNB NF4 | 4.55 |
| `qwen35_4b_cuda` | `Qwen/Qwen3.5-4B` | BNB NF4 | 9.32 |
| `qwen35_9b_cuda` | `Qwen/Qwen3.5-9B` | BNB NF4 | 19.31 |
| `internvl35_2b_cuda` | `OpenGVLab/InternVL3_5-2B-HF` | BNB NF4 | 4.70 |
| `internvl35_4b_cuda` | `OpenGVLab/InternVL3_5-4B-HF` | BNB NF4 | 9.47 |
| `internvl35_8b_cuda` | `OpenGVLab/InternVL3_5-8B-HF` | BNB NF4 | 17.06 |
| `gemma4_e2b_cuda` | `google/gemma-4-E2B-it` | BNB NF4 | 10.25 |
| `gemma4_e4b_cuda` | `google/gemma-4-E4B-it` | BNB NF4 | 15.99 |
| `gemma4_12b_cuda` | `google/gemma-4-12B-it` | BNB NF4 | 23.92 |
| `ministral3_3b_cuda` | `mistralai/Ministral-3-3B-Instruct-2512-BF16` | BNB NF4 | 7.70 |
| `ministral3_8b_cuda` | `mistralai/Ministral-3-8B-Instruct-2512-BF16` | BNB NF4 | 17.84 |
| `ministral3_14b_cuda` (optional) | `mistralai/Ministral-3-14B-Instruct-2512-BF16` | BNB NF4 | 27.89 |
| `llava_onevision_7b_cuda` | `llava-hf/llava-onevision-qwen2-7b-ov-hf` | BNB NF4 | 16.06 |
| `minicpm_v26_cuda` (excluded from baseline; gated) | `openbmb/MiniCPM-V-2_6` | BNB NF4, legacy custom code | 16.20 |
| `minicpm_v46_cuda` | `openbmb/MiniCPM-V-4.6` | BF16, no quantization | 2.60 |

The 13 enabled entries total approximately **159 GB** of source weights; all 16
total approximately **205 GB**. Reserve **230–250 GB** including download caches,
tokenizers and dependencies, excluding datasets/results. Quantization occurs in
memory during loading and does not shrink the original checkpoint on disk.
These totals replace the earlier mixed Ollama/HF estimate of 107 GB.

Ministral BF16 repositories contain duplicate consolidated and Transformers
weight formats. The downloader excludes `consolidated*.safetensors` and
`original/*`, downloading the Transformers shards only. Re-running the same
revision reuses the cache. Extra revisions/copies consume extra space.

NF4 applies to eligible linear layers; embeddings, output heads and excluded
vision/projector/audio modules stay at the selected dtype. The exact exclusion
list and actual quantized module names are saved with results. It is not correct
to describe every tensor as 4-bit. `dtype` is also the NF4 computation dtype.

## Download and run, step by step

### 1. Activate the environment

From the repository directory:

```bash
source /home/dellpro2/miniconda3/etc/profile.d/conda.sh
conda activate decision-making-rtx5080
python -m pip install -e '.[cuda,video,notebook]'
python -m pip check
nvidia-smi
```

Installing runtime packages does not download model weights. The CUDA extra
includes Transformers, Accelerate, bitsandbytes, SentencePiece and timm. SDPA is
the baseline attention implementation; Flash Attention is not required.

### 2. Choose a single cache directory

The default is the standard Hugging Face cache. To place it explicitly on the
project partition, for example:

```bash
export HF_HUB_CACHE=/home/dellpro2/JonasK/cache/huggingface/hub
export HF_XET_CACHE=/home/dellpro2/JonasK/cache/huggingface/xet
```

Use these same variables in the terminal or notebook kernel that runs inference.
Alternatively specify `--cache-dir` for downloads and matching `cache_dir` in
each model's YAML settings. `cache_dir` means the Hub cache, not a snapshot folder.

### 3. Inspect the plan without downloading

```bash
python -m models.download_models --config experiments/configs/baseline_rtx5080.yaml
python -m models.download_models --all
```

Both commands are offline dry runs. They list exact checkpoints, revisions and
source-weight sizes. `--all` includes optional Qwen 0.8B and Ministral 14B.

### 4. Download Qwen 4B first

When ready to download weights, explicitly use `--execute`:

```bash
python -m models.download_models --models qwen35_4b_cuda --execute
```

This downloads the pinned source snapshot without loading it onto the GPU.

### 5. Download the enabled study models

```bash
python -m models.download_models --config experiments/configs/baseline_rtx5080.yaml --execute
```

To download all 16, including both optional checkpoints:

```bash
python -m models.download_models --all --execute
```

Downloads are sequential and resumable through the Hub cache. A failed model is
reported and the downloader continues with the remaining checkpoints. The final
JSON summary lists successes and failures; the command exits with status 1 if
any checkpoint failed, even when later downloads succeeded. User interrupts stop
the batch. Repeat the command after resolving access/network problems; previously
completed snapshots are reused. Only explicit `--execute` accesses the Hub.

### 6. Resolve MiniCPM-V 2.6 access if needed

The original 2.6 repository is gated. Visit
[openbmb/MiniCPM-V-2_6](https://huggingface.co/openbmb/MiniCPM-V-2_6), complete its
access requirements, and authenticate locally with `hf auth login`. Then retry:

```bash
python -m models.download_models --models minicpm_v26_cuda --execute
```

An authenticated account can still receive HTTP 403 until the model owner grants
access. The downloader reports the model access URL and does not change accounts
or substitute checkpoints. MiniCPM-V 4.6 can be downloaded independently:

```bash
python -m models.download_models --models minicpm_v46_cuda --execute
```

Do not put tokens in YAML or Git. Only this legacy entry enables
`trust_remote_code: true`, executing Python from its pinned local snapshot.
Its Transformers 4-era custom code is not a verified real-model run under the
current Transformers 5 environment. The adapter handles its distinct processor,
image placeholders and output boundary explicitly; if its upstream implementation
is incompatible, isolate a compatible environment before measuring it. Do not
silently substitute another checkpoint or downgrade the shared environment.

### 7. Select a small experiment and prepare inputs

Copy `baseline_rtx5080.yaml` to a new YAML in the same directory and initially
keep only `qwen35_4b_cuda` under `models`. Use a real exported sample directory:

```bash
python -m llm_pipeline prepare --config experiments/configs/baseline_rtx5080.yaml --samples /absolute/path/to/exported_samples
```

Prepared samples need `scene.json`, `manifest.json`, and the declared camera
image. Existing scene definitions contain Mac `/Volumes/...` paths: supply real
Linux exports/paths. Downloads do not install or convert datasets.

### 8. Run the selected checkpoint

After reducing the model list in your copied config:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python -m llm_pipeline run --config experiments/configs/rtx5080_smoke.yaml --samples /absolute/path/to/exported_samples
```

In this example the copied config is named `rtx5080_smoke.yaml`; create that copy
in step 7. Keep `local_files_only: true`. Missing snapshots fail with download
instructions. Increase the model list only after validating the first run.

## All YAML model options

The first model in `baseline_rtx5080.yaml` documents every option and defines a
YAML anchor. Later entries merge these settings and override ID/checkpoint,
revision and precision. Remove entries to select a subset; uncomment optional
entries when needed. Each ID selects its matching family wrapper.

| Setting | Default / choices | Meaning |
|---|---|---|
| `id` | Catalog CUDA ID | Registry/family and experiment output directory |
| `checkpoint` | Official repository for ID | Override only with matching family and its own explicit revision |
| `revision` | Pinned commit SHA | Download/load exactly this snapshot |
| `quantization` | `nf4`, `int8`, `none` | BNB NF4/int8 or unquantized dtype; defaults from catalog |
| `dtype` | `bfloat16`, `float16`, `float32` | Unquantized weights and NF4 compute dtype |
| `device` | `cuda:0`, another `cuda:N` | Single selected GPU; no automatic CPU offload |
| `attn_implementation` | `sdpa`, `eager`, `flash_attention_2` | Attention backend; FA2 needs compatible separately installed kernels; MiniCPM2.6 rejects eager |
| `bnb_double_quant` | `true` / `false` | Nested NF4 scale quantization; has no effect for int8/none |
| `local_files_only` | `true` | Refuse implicit downloads; false explicitly permits snapshot fetching |
| `cache_dir` | `null` or directory | Match the cache used during download |
| `trust_remote_code` | `false`; `true` for MiniCPM2.6 | Allow pinned snapshot custom Python |
| `max_tokens` | `2000`, positive integer | Maximum new tokens, including any generated thinking |
| `temperature` | `0.2`, nonnegative | Zero uses greedy decoding; positive uses sampling |
| `top_p` | `0.95`, `(0,1]` | Sampling nucleus threshold; inactive for greedy decoding |
| `top_k` | `20`, integer ≥0 | Sampling candidate limit; zero disables; inactive for greedy |
| `repetition_penalty` | `1.0`, positive | Generation repetition penalty |
| `seed` | `42`, integer ≥0 | Reset RNG per request; not a promise of exact GPU determinism |
| `enable_thinking` | `false` | Supported for Qwen3.5, Gemma4, MiniCPM4.6; other wrappers reject true |
| `thinking_budget` | `null` | CUDA token-level thinking budget is unsupported and rejects non-null; retained for existing MLX configurations |
| `max_input_tokens` | `8192`, positive integer | Reject larger expanded image/text prompts without truncation |
| `image_max_edge` | `1024`, positive integer | Aspect-preserving image downsize before native family processing |
| `max_image_tiles` | `4`, positive integer | InternVL `max_patches` / MiniCPM `max_slice_nums`; other families reject non-default values |
| `downsample_mode` | `16x`, `4x` | MiniCPM4.6 image compression; other families reject `4x` |

The pinned InternVL HF templates do not expose an enable_thinking switch, so
the adapter adds the closed assistant prefill `<think>\n\n</think>\n\n` to the
original multimodal template for each request. Cached template files are never
modified. This suppresses the initial open thinking section; it is not a native
InternVL `enable_thinking` option.
The common pixel edge limit does not equalize family-specific visual token counts.

Gemma checkpoints construct their audio tower even for text-only requests. The
Gemma wrapper therefore maps attention backends per component: the requested
backend remains the default for text/vision, while `audio_config` uses `eager`
because Transformers' Gemma4AudioModel does not support SDPA or Flash Attention.
`load.effective_attn_implementation` records the resulting mapping alongside
the originally requested settings.

### Finite action JSON and system messages

CUDA sessions pass the saved system resource as a real `system` message. Its
identical leading text is removed from the `user` message; scene facts, image
attachments and the no-image note remain available. The saved `prompt.txt`
continues to contain the complete rendered request for review and provenance.

For object schemas with exactly one required string field `action`, an enum and
`additionalProperties: false`, native CUDA generation is restricted to the enum's
complete JSON objects. The readable action set therefore permits exactly five
responses. A token-prefix constraint excludes explanations and thinking text and
allows EOS only after a complete response. `max_tokens` must accommodate every
candidate plus EOS; actual generation is capped at the longest candidate plus
EOS. Multi-field response schemas retain unrestricted generation. Legacy
MiniCPM-V 2.6 explicitly rejects finite-response decoding; it is not included in
the 13-model baseline.

Request metadata records the actual system text, assistant prefill, allowed
responses and effective output-token limit. These controls affect generation
and should be held consistent when comparing runs; JSON validity does not
establish that the chosen action is correct. The implementation and validation
are recorded in `agents/reports/INTERNVL-JSON-CONTROL/`.

## Use a wrapper directly, like MLX

```python
from PIL import Image
from models.qwen35_cuda import Qwen35CUDA, GenerationOptions, ModelLoadOptions

# Constructor loads by default, following the existing MLX wrapper behavior.
model = Qwen35CUDA(load_options=ModelLoadOptions(
    revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
    quantization="nf4", local_files_only=True,
))
try:
    with Image.open("camera.jpg") as source:
        image = source.convert("RGB")
    try:
        answer = "".join(model.generate(
            "Describe the road obstruction.", images=[image],
            options=GenerationOptions(max_tokens=200, temperature=0),
        ))
    finally:
        image.close()
    print(answer)
finally:
    model.unload()
```

For explicit lifecycle control construct with `autoload=False`, then call
`load()`, `generate(...)`, and `unload()`. All family modules re-export the same
option dataclasses. The original MLX files are unchanged.

## Validation and measurement

Saved `result.json` includes resolved loading metadata, precision/exclusions,
actual quantized module names, runtime versions, expanded input/output token
counts, effective request settings and processed image sizes. The existing
`elapsed_s` includes image decoding/preprocessing and generation, excluding
loading. CUDA synchronization ensures completed GPU work is included. Separate
warm-up from measured samples, fix sample order/cache policy, and compare median
and p95 batch-one latency. No latency or VRAM-fit claims follow from mock tests.

## Primary implementation sources

Read/checked 2026-11-29:

- [Qwen3.5 model card](https://huggingface.co/Qwen/Qwen3.5-4B)
- [Gemma4 model card](https://huggingface.co/google/gemma-4-E4B-it)
- [Ministral BF16 source and file formats](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512-BF16/tree/main)
- [InternVL Transformers documentation](https://huggingface.co/docs/transformers/model_doc/internvl)
- [LLaVA-OneVision model card](https://huggingface.co/llava-hf/llava-onevision-qwen2-7b-ov-hf)
- [MiniCPM2.6 usage](https://github.com/OpenBMB/MiniCPM-V/blob/main/docs/minicpm_v2dot6.md)
- [Official legacy generation/processing code](https://huggingface.co/openbmb/MiniCPM-V-2_6-int4/tree/main), inspected for API behavior only; weights are not used
- [MiniCPM4.6 model card](https://huggingface.co/openbmb/MiniCPM-V-4.6)
- [Transformers bitsandbytes quantization](https://huggingface.co/docs/transformers/quantization/bitsandbytes)

Native APIs were also checked against installed Transformers 5.24.1 source.
