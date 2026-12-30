# Local model inference

Run these commands from the repository root with the project's Python environment.
One request contains text, optional system instructions and at most one local JPEG
or PNG file. The runner uses local weights and never downloads a model.

```bash
PYTHONPATH=src python -m models --help
PYTHONPATH=src python -m models qwen35_4b_cuda qwen38_27b_gguf \
    --prompt "Describe the scene in one sentence." --image /path/to/camera.jpg
```

Pass a single model ID to run one backend. Omit `--image` for text only.
The CLI prints the model ID, elapsed inference time and answer for each model.

## Local setup

- **Transformers** uses the project's `cuda` dependencies and the cached
  [Qwen3.5-4B revision](transformers/catalog.py) on `cuda:0`. Set `HF_HUB_CACHE`
  to the Hub cache directory if it is outside the default location. The
  [loading settings](transformers/config.py) use NF4 and bfloat16.
- **GGUF** uses the model and vision projector from the
  [Qwen3.8-27B catalog entry](gguf/catalog.py). Both files must be under
  `$GGUF_ROOT/qwen38_27b_gguf/<revision>/`. The default root is
  `runs/large_models/weights`. Set `LLAMA_SERVER` to the llama.cpp executable
  or use the existing b13171 runtime receipt or a compatible `llama-server`
  on `PATH`. The runner starts and stops its own local server.

## Multiple requests

With `src` on the Python path, prepare requests once and pass them to
[run_models](pipeline.py).

```python
from models.pipeline import run_models
from models.types import GenerationConfig, ModelRequest

requests = [
    ModelRequest("Name one visible feature of a traffic light."),
    ModelRequest("Name one visible feature of a stop sign."),
]
results = run_models(
    ["qwen35_4b_cuda", "qwen38_27b_gguf"],
    requests,
    GenerationConfig(max_tokens=32),
)
for result in results:
    print(result.model_id, result.text, result.inference_time_s)
```

[The manager](manager.py) creates each model without loading it. The pipeline
loads it once, processes every request in order, and unloads it before moving
to the next model. A failed load or generation stops the run after cleanup.
Each [result](types.py) measures request preparation and generation in seconds,
excluding startup and unloading. The two example IDs use different checkpoints.

Run the offline checks without CUDA, weights or an installed server.

```bash
PYTHONPATH=src python -m unittest discover -s src/models/tests -v
```

## From a prompt to a GGUF answer

During `model.load()`, [GGUFSession](gguf/session.py) checks `GET /health`
without a request body. HTTP 503 means the server is still loading.

Both backends use [ModelRequest.messages()](types.py) to prepare the chat.
You can inspect the messages without loading either model.

```python
from models.types import GenerationConfig, ModelRequest

request = ModelRequest(
    prompt="The vehicle ahead is stationary. What should we do?",
    system_prompt="You are a driving assistant.",
)
config = GenerationConfig(max_tokens=100)
print(request.messages())
```

If you omit `system_prompt`, the list contains only the user message.
If you supply an image, it comes before the text in the user's `content` list.

For `qwen38_27b_gguf`, `model.generate(request, config)` sends the following
JSON body (the payload) to `POST /v1/chat/completions`. HTTP 503 here raises
a generation error.

```json
{
  "model": "qwen38_27b_gguf",
  "messages": [
    {"role": "system", "content": "You are a driving assistant."},
    {
      "role": "user",
      "content": [
        {"type": "text", "text": "The vehicle ahead is stationary. What should we do?"}
      ]
    }
  ],
  "max_tokens": 100,
  "temperature": 0.0,
  "top_p": 0.95,
  "top_k": 20,
  "seed": 42,
  "min_p": 0.0,
  "chat_template_kwargs": {"enable_thinking": false},
  "stream": false
}
```

Here is an illustrative response. `generate()` puts the assistant's content
in `result.text` and the token counts in `result.input_tokens` and
`result.output_tokens`.

```json
{
  "choices": [
    {"message": {"role": "assistant", "content": "{\"action\":\"WAIT\"}"}}
  ],
  "usage": {"prompt_tokens": 125, "completion_tokens": 5}
}
```
