# FastVLM, Alpamayo 1.5 VQA and Dolphins: integration research

**Research date: 29 November 2026.** This note preserves the model-integration research and the follow-up discussion about Alpamayo's front-camera history. It concerns the existing high-level driving-decision pipeline and an RTX 5080 with 16 GB VRAM.

**Status:** research and proposed integration only. No weights were downloaded, no inference benchmarks were run, and none of the three proposed wrappers was implemented as part of this research. Resource assessments below are estimates or published requirements, not measurements on this machine or dataset. The repository's other CUDA wrappers are separate work.

## 1. Main findings

All three models could have wrappers exposing the same lifecycle as the existing MLX models:

```python
model.load()
model.generate(prompt, images=images, options=options)
model.unload()
```

Their internal loading, prompt formatting, image processing and output extraction differ substantially. Changing only a model ID in the generic Transformers wrapper is insufficient.

| Model/checkpoint | Intended task | Proposed study input | RTX 5080 feasibility assessment |
|---|---|---|---|
| `apple/FastVLM-1.5B` | Efficient general image understanding and visual question answering | One front-camera image and the existing decision prompt | Most straightforward addition; FP16 is a sensible first configuration, subject to a compatibility and memory smoke test |
| `nvidia/Alpamayo-1.5-10B`, using VQA mode | Driving reasoning, question answering and trajectory generation | A short, ordered front-camera sequence and a question | Standard full-checkpoint loading exceeds 16 GB VRAM; a reduced-memory implementation requires investigation |
| Dolphins, official composite checkpoint | Driving-video understanding, explanations and control prediction | Historical driving clip and question; optionally measured vehicle history | Custom older software stack requires compatibility work; full FP16 is a difficult fit |

**Practical integration order:** FastVLM first; Dolphins after a compatibility/memory prototype; Alpamayo VQA when a larger GPU or a validated reduced-memory path is available. This order concerns feasibility. It is not a ranking of accuracy on this project's labels.

## 2. FastVLM-1.5B

### Purpose and relevance

FastVLM combines an efficient vision encoder with a language model. Its contribution is reducing image-encoding cost and visual token count. It is useful as a small general-purpose efficiency baseline, but its published evaluations do not establish accuracy for this project's high-level driving decisions.

The advertised 85× time-to-first-token improvement concerns a different model size and experimental setup. It must not be presented as an expected speedup for FastVLM-1.5B on the RTX 5080. See the [FastVLM paper](https://arxiv.org/abs/2412.13303) and [official repository](https://github.com/apple-aiml-research/ml-fastvlm).

### Direct Python wrapper

The [official Hugging Face checkpoint](https://huggingface.co/apple/FastVLM-1.5B) includes a direct CUDA/Transformers example using:

- `AutoModelForCausalLM` with custom model code, rather than the generic image-text model loader used by our native CUDA wrappers.
- The model's own vision processor.
- A special image placeholder inserted into the tokenized prompt.
- `model.generate(..., images=pixel_values)`.

A proposed `src/models/fastvlm_cuda.py` wrapper would implement this loading and input-preparation path while preserving the existing lifecycle and text-output contract. The official example uses `trust_remote_code=True`; pin the model/code revision for reproducibility. Check output-token handling rather than assuming that every backend returns the prompt and generated tokens in the same format.

### Required and useful inputs

**Required:** text and an RGB image. The demonstrated image-question path does not require ego-motion, camera calibration, depth or a map.

**Useful context:** measured ego speed, intended maneuver and available traffic context can be included in the same prompt used for other models. This may help distinguish visually similar situations requiring different actions; it is a study recommendation, not a measured accuracy benefit.

**Preprocessing:** convert to RGB and use the released vision processor. Inspect its resize/crop behavior on the actual camera images so important road edges and signs remain visible. Do not silently replace the model processor with another family's image transformations.

**Precision recommendation:** begin with FP16, then investigate quantization if useful for the study. This configuration has not been tested in the current environment.

## 3. Alpamayo 1.5 VQA

### Purpose and the two inference paths

Alpamayo is designed for driving reasoning and action prediction. **VQA is an inference mode of the released 10B checkpoint, not a separately released small VQA checkpoint.** The [official repository](https://github.com/NVlabs/alpamayo1.5#inference-methods) exposes two paths:

| Method | Output | Relationship to the current study |
|---|---|---|
| `generate_text()` | Extracted text fields, including question answers | Appropriate for requesting the existing high-level driving decision |
| `sample_trajectories_from_data_with_vlm_rollout()` | Reasoning followed by diffusion-based trajectory predictions | Requires a separate trajectory evaluation setup |

Use VQA mode for the current high-level action-label study. Do not introduce trajectory-to-label conversion implicitly: such a conversion would need its own definition and validation.

### Direct Python wrapper

The [official VQA notebook](https://github.com/NVlabs/alpamayo1.5/blob/main/notebooks/inference_vqa.ipynb) uses a front-camera sequence and a question. Its text-generation call does not receive ego-motion history. Own camera images can therefore be used without converting the dataset into NVIDIA's dataset format or using the example dataset loader.

A proposed `src/models/alpamayo15_vqa_cuda.py` wrapper would:

1. Load the custom `Alpamayo1_5` class.
2. Convert the selected images into ordered frame tensors.
3. Build the question with `create_vqa_message()`.
4. Apply the official processor and chat formatting.
5. Call `generate_text()` and return the extracted `answer` field.

The [message-building helper](https://github.com/NVlabs/alpamayo1.5/blob/main/src/alpamayo1_5/helper.py) supports camera labels and configurable frame counts. Frame counts must match the supplied camera grouping. A single image is technically representable, but the documented temporal configuration uses four frames per camera at 10 Hz. Treat single-image and temporal evaluation as separate conditions.

### What full trajectory generation additionally needs

According to the [model card](https://huggingface.co/nvidia/Alpamayo-1.5-10B), the documented full trajectory configuration uses:

- Multiple camera sequences: front-wide, front-telephoto, cross-left and cross-right by default.
- Four frames per camera at 10 Hz, described as a 0.4-second history window.
- Associated timestamps.
- Ego-motion history: 16 positions and 3×3 rotation matrices at 10 Hz.
- Correct coordinate transformations and temporal alignment.
- Optional navigation guidance.

The documented processor downsamples 1080×1920 images to approximately 320×576. The trajectory output contains 64 future waypoints at 10 Hz, covering 6.4 seconds. These full-trajectory inputs are not prerequisites for the demonstrated VQA call.

### Memory, environment and decoding limitations

NVIDIA specifies at least 24 GB VRAM for the released model. Standard full-checkpoint BF16 loading is unsuitable for the 16 GB RTX 5080. Quantization or loading only the necessary VQA components could be investigated, but neither is validated here. The published approximately 24 GB single-sample inference figure concerns trajectory inference; it is not a measured VQA-only requirement. See [hardware guidance](https://github.com/NVlabs/alpamayo1.5#prerequisites) and the [model card](https://huggingface.co/nvidia/Alpamayo-1.5-10B).

The released environment uses Python 3.12 and different package versions from the current project environment. Use an isolated environment for evaluation instead of blindly replacing the working environment's packages. See the [dependency specification](https://github.com/NVlabs/alpamayo1.5/blob/main/pyproject.toml).

The current [`generate_text()` implementation](https://github.com/NVlabs/alpamayo1.5/blob/main/src/alpamayo1_5/models/base_model.py) forces sampling. A wrapper must implement and record the effective decoding policy before treating a YAML value such as `temperature: 0` as greedy generation. Options unsupported by a backend must be rejected or explicitly adapted, rather than silently accepted.

## 4. Alpamayo follow-up: front-camera images from the last few seconds

### Is a front-camera sequence plus the prompt appropriate?

**Yes.** Front-camera images available before the decision, together with the question/prompt, are valid inputs for the demonstrated VQA path. The official VQA notebook uses the front camera without passing ego-motion history to text generation.

However, a multi-second history is an experimental choice, not the documented standard. NVIDIA describes four frames per camera at 10 Hz as a 0.4-second history window. Four samples at 100 ms spacing have 300 ms between the first and last sample; retain the actual frame times rather than inferring timestamps from that window description.

Recommended comparison:

| Condition | Front-camera input | Purpose |
|---|---|---|
| Single-image baseline | Latest available frame | Compare with the existing image-based pipeline |
| Recommended starting point | Four consecutive frames at 10 Hz | Stay close to the documented temporal setup |
| Longer-history experiment | For example, eight frames covering two seconds | Test whether longer observation helps maneuver decisions |

The helper can represent a configurable number of frames. This does not establish that longer sequences improve accuracy, nor guarantee that every sequence length fits memory/context limits. Additional frames increase processing and memory requirements. See the [VQA example](https://github.com/NVlabs/alpamayo1.5/blob/main/notebooks/inference_vqa.ipynb), [input specification](https://huggingface.co/nvidia/Alpamayo-1.5-10B) and [helper implementation](https://github.com/NVlabs/alpamayo1.5/blob/main/src/alpamayo1_5/helper.py).

### Input preparation recommendations

1. Order images from oldest to newest, ending at or before the decision cutoff. Include no future frames, and respect what was actually available at the cutoff.
2. Define the sampling interval explicitly. Four images spread across three seconds differ substantially from four images at 10 Hz.
3. Preserve actual timestamps in the experiment records. The default helper adds frame indices rather than elapsed seconds. For longer or irregular sequences, describing the timing in the prompt is a reasonable adaptation to evaluate; it is not a validated replacement for the documented cadence.
4. Use the official image processor. Preserve the full source camera view before model-specific processing and inspect any resize/crop behavior.
5. Include measured ego speed, the intended route or maneuver when available, and the exact allowed output labels. Missing information stays unknown; do not invent vehicle state.

Example question text, to be combined with the existing action definitions and response schema:

```text
The images show the front camera in chronological order.
Frame times relative to the decision: -0.3, -0.2, -0.1, 0.0 seconds.

Ego speed: [measured speed, or unknown].
Intended maneuver: [route instruction, or unknown].

What high-level driving action should the ego vehicle take now?
Return the answer using the provided action labels and JSON schema.
```

Start with four front-camera frames at 10 Hz and the existing prompt. Evaluate a two-second history separately. Its benefit must be measured; more images alone do not establish an ideal input.

## 5. Dolphins

### Purpose and relevance

Dolphins is a driving-specialized multimodal assistant. The research covers driving behavior descriptions, explanations, control-signal forecasting and conversations about driving scenes. It is a relevant driving-specific baseline, although its native outputs do not directly match this project's action-label schema. See the [Dolphins paper](https://arxiv.org/abs/2312.00438) and [official repository](https://github.com/SaFo-Lab/Dolphins).

### Composite loading and wrapper

The [official model factory](https://github.com/SaFo-Lab/Dolphins/blob/main/mllm/src/factory.py) and [inference script](https://github.com/SaFo-Lab/Dolphins/blob/main/inference.py) assemble:

- The `anas-awadalla/mpt-7b` language model and tokenizer.
- A CLIP ViT-L/14 vision encoder at 336-pixel resolution.
- Flamingo-style multimodal components and LoRA.
- The released `gray311/Dolphins` checkpoint, `checkpoint.pt`.

The Dolphins checkpoint is not a standalone model that the existing generic loader can load by itself. A proposed `src/models/dolphins_cuda.py` wrapper would need the composite construction, component caching, model-specific prompt and output extraction.

### Images, video and auxiliary information

The example samples 16 frames from a video and passes a tensor grouping those frames together. For a single front-camera clip, its shape is conceptually `[batch, media, frames, channels, height, width]`, typically `[1, 1, 16, 3, 336, 336]`. Do not substitute unrelated camera views for consecutive temporal frames without defining that as a distinct adaptation.

A wrapper could expose:

- **Single-image mode:** one frame in the required tensor structure. The core accepts that shape, but motion evidence is absent.
- **Video mode:** an ordered sequence sampled from an explicitly defined historical window.
- **Optional vehicle context:** measured speed and available control history in the prompt, particularly for forecasting questions. Different signals and units must not be substituted without conversion and validation.

The example's still-image handling needs fixing: it returns a single PIL image where later preprocessing expects an iterable of frames. The wrapper should normalize a still image to a one-frame list. See the [inference script](https://github.com/SaFo-Lab/Dolphins/blob/main/inference.py) and [core vision/generation code](https://github.com/SaFo-Lab/Dolphins/blob/main/mllm/src/flamingo.py).

The example samples across the supplied video's full duration. For this study, first restrict the video to history available at the decision cutoff; otherwise the sampling could expose future evidence. Record actual frame times, interval and history duration. Repeating one image does not supply real motion information.

### Environment and precision limitations

The [released requirements](https://github.com/SaFo-Lab/Dolphins/blob/main/requirements.txt) include PyTorch 2.0 and Transformers 4.28. Blindly reproducing that older stack is unsuitable for the RTX 5080. Validate/port the custom code against a modern CUDA-capable stack instead.

Full FP16 leaves little memory headroom on a 16 GB GPU once the language model, vision model, multimodal modules, activations and cache are included. Quantizing this composite model requires additional implementation and validation; no working 4-bit configuration is established by this research.

## 6. Shared pipeline changes proposed for later implementation

At the time of inspection, [`CUDASession.generate()`](../src/llm_pipeline/inference/cuda.py) forwards one image, while [`PreparedPrompt`](../src/llm_pipeline/types.py) stores one image path. `LoadedSample.images` can hold additional views, but those are not an ordered temporal request. Existing single-image behavior must be distinguished from the proposed extensions below.

1. **Add ordered media records:** image path, camera/view ID, timestamp and frame index. Keep the existing single-image path compatible where practical.
2. **Select frames centrally:** define the history window, sampling policy and decision cutoff. Models should receive the evidence selected for their experiment condition, rather than independently selecting different history.
3. **Preserve provenance:** save the selected files/hashes, actual timestamps, camera identities, sampling policy and processing settings. Track source/availability timing where applicable.
4. **Keep model-specific processing in each wrapper:** loading, transforms, special tokens, tensor construction and output extraction differ by family.
5. **Retain the same action contract:** request the existing labels and JSON schema, preserve raw answers and count invalid outputs explicitly. Do not silently translate free-form output using another LLM.
6. **Measure comparable quantities:** preprocessing time, generation time, output length, peak VRAM, frame count, resolution and effective decoding settings. Separate loading/warm-up from resident inference.
7. **Validate capability-specific options:** a shared option name does not guarantee identical meaning across backends. Record effective settings and reject unsupported options.

These are proposed changes only. Saving this note does not implement or authorize the wrappers, dataset extraction changes or temporal input contract.

## 7. Study design and next steps

Run separate comparisons:

- **Single front image:** identical image and available text context, with the same action schema. A video model's one-frame adaptation should be identified as such.
- **Temporal front-camera input:** matched historical evidence and explicit frame/time budgets for models supporting that experiment. Differences in history length should be a controlled variable.
- **Optional multi-camera condition:** matched camera evidence and timing. Keep this separate from front-only results.

Otherwise, increased evidence could explain an apparent model-quality improvement. More frames, extra views, a different prompt and a new model should not all change in one uncontrolled comparison. Keep related samples from the same driving event in the same dataset split.

Evaluate action quality, schema validity and inference time separately. A faster invalid answer is not a successful inference result. No published general benchmark establishes which of these models is most accurate on the current maneuver labels.

Suggested integration gates:

1. FastVLM: revision-pinned FP16 smoke test, image-transform inspection and one schema-constrained request.
2. Dolphins: modern-stack compatibility prototype, component-loading verification and measured memory before committing to full integration.
3. Alpamayo VQA: establish a sufficient-memory GPU or validate a reduced-memory implementation; then compare one frame, four frames at 10 Hz and a separately defined longer history.

No model-download command or official example that implicitly downloads weights/data was executed for this research.

## 8. Primary sources

Sources were consulted for the original research on **29 November 2026**. Repository `main` branches and model pages are mutable; their URLs below are references, not pinned implementation revisions. Pin actual commit/model/processor revisions before experiments. Paper identifiers and release names distinguish the studied versions.

| Source | Year/version | Link |
|---|---|---|
| FastVLM: Efficient Vision Encoding for Vision Language Models | arXiv:2412.13303; CVPR 2025 | [Paper](https://arxiv.org/abs/2412.13303) |
| Apple FastVLM repository | `main`, accessed 2026-11-29 | [Repository](https://github.com/apple-aiml-research/ml-fastvlm) |
| Apple FastVLM-1.5B model card and Transformers example | `apple/FastVLM-1.5B`, accessed 2026-11-29 | [Checkpoint](https://huggingface.co/apple/FastVLM-1.5B) |
| NVIDIA Alpamayo 1.5 repository and inference methods | Release 1.5, `main`, accessed 2026-11-29 | [Repository](https://github.com/NVlabs/alpamayo1.5) |
| NVIDIA Alpamayo 1.5 model card | `nvidia/Alpamayo-1.5-10B`, 2026 | [Model card](https://huggingface.co/nvidia/Alpamayo-1.5-10B) |
| Alpamayo VQA inference notebook | `main`, accessed 2026-11-29 | [Notebook](https://github.com/NVlabs/alpamayo1.5/blob/main/notebooks/inference_vqa.ipynb) |
| Alpamayo message and processor helpers | `main`, accessed 2026-11-29 | [helper.py](https://github.com/NVlabs/alpamayo1.5/blob/main/src/alpamayo1_5/helper.py) |
| Alpamayo text generation implementation | `main`, accessed 2026-11-29 | [base_model.py](https://github.com/NVlabs/alpamayo1.5/blob/main/src/alpamayo1_5/models/base_model.py) |
| Alpamayo dependency specification | `main`, accessed 2026-11-29 | [pyproject.toml](https://github.com/NVlabs/alpamayo1.5/blob/main/pyproject.toml) |
| Dolphins: Multimodal Language Model for Driving | arXiv:2312.00438; ECCV 2024 | [Paper](https://arxiv.org/abs/2312.00438) |
| Dolphins official repository | `main`, accessed 2026-11-29 | [Repository](https://github.com/SaFo-Lab/Dolphins) |
| Dolphins inference and frame preparation | `main`, accessed 2026-11-29 | [inference.py](https://github.com/SaFo-Lab/Dolphins/blob/main/inference.py) |
| Dolphins composite model factory | `main`, accessed 2026-11-29 | [factory.py](https://github.com/SaFo-Lab/Dolphins/blob/main/mllm/src/factory.py) |
| Dolphins core vision and generation implementation | `main`, accessed 2026-11-29 | [flamingo.py](https://github.com/SaFo-Lab/Dolphins/blob/main/mllm/src/flamingo.py) |
| Dolphins dependency specification | `main`, accessed 2026-11-29 | [requirements.txt](https://github.com/SaFo-Lab/Dolphins/blob/main/requirements.txt) |
