"""Exercise the model interfaces offline with a temporary local HTTP server."""

import base64
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
from PIL import Image

from models import manager
from models.types import GenerationConfig, ModelRequest


FAKE_SERVER = """
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os, sys
from pathlib import Path

port = int(sys.argv[sys.argv.index("--port") + 1])
key = sys.argv[sys.argv.index("--api-key") + 1]

class Handler(BaseHTTPRequestHandler):
    health_checks = 0
    generation_requests = 0

    def reply(self, body, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        assert self.path == "/health"
        Handler.health_checks += 1
        if Handler.health_checks == 1:
            return self.reply({"status": "loading"}, 503)
        self.reply({"status": "ok"})

    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        assert self.headers["Authorization"] == "Bearer " + key
        assert Handler.health_checks >= 2
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Path(__file__).with_suffix(".json").write_text(json.dumps([os.getpid(), payload]))
        Handler.generation_requests += 1
        if Handler.generation_requests == 1:
            return self.reply({"error": "busy"}, 503)
        self.reply({"choices": [{"message": {"content": "WAIT"}}],
                    "usage": {"prompt_tokens": 23, "completion_tokens": 1}})

HTTPServer(("127.0.0.1", port), Handler).serve_forever()
"""


class BackendTests(unittest.TestCase):
    def test_unloaded_models_reject_generation_and_allow_cleanup(self):
        for model_id in ("qwen35_4b_cuda", "qwen38_27b_gguf"):
            with self.subTest(model_id=model_id):
                model = manager.create_model(model_id)
                with self.assertRaisesRegex(RuntimeError, "(?i)load"):
                    model.generate(ModelRequest("Decide"), GenerationConfig())
                model.unload()

    def test_transformers_loads_pinned_weights_offline_and_decodes_only_the_answer(self):
        torch, transformers = MagicMock(), MagicMock()
        torch.cuda.is_available.return_value = True
        load_processor = transformers.AutoProcessor.from_pretrained
        load_weights = transformers.AutoModelForImageTextToText.from_pretrained
        processor = load_processor.return_value
        processor.apply_chat_template.return_value.to.return_value = {"input_ids": np.array([[10, 11]])}
        load_weights.return_value.generate.return_value = np.array([[10, 11, 42]])
        processor.decode.return_value = "WAIT"

        request = ModelRequest("Decide")
        config = GenerationConfig(max_tokens=1)
        with patch.dict(sys.modules, torch=torch, transformers=transformers):
            model = manager.create_model("qwen35_4b_cuda")
            try:
                model.load()
                result = model.generate(request, config)
                processor.decode.assert_called_once_with([42], skip_special_tokens=True)

                processor.decode.return_value = " \n"
                with self.assertRaisesRegex(ValueError, "no final answer"):
                    model.generate(request, config)
            finally:
                model.unload()
            with self.assertRaisesRegex(RuntimeError, "(?i)load"):
                model.generate(request, config)

        for loader in (load_processor, load_weights):
            self.assertEqual(loader.call_args.args, (model.spec.checkpoint,))
            self.assertEqual(loader.call_args.kwargs["revision"], model.spec.revision)
            self.assertIs(loader.call_args.kwargs["local_files_only"], True)
        self.assertEqual((result.text, result.input_tokens, result.output_tokens), ("WAIT", 2, 1))

    def test_gguf_request_and_process_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            server = root / "llama-server"
            server.write_text(f"#!{sys.executable} -I\n" + FAKE_SERVER)
            server.chmod(0o700)
            image = root / "camera.png"
            Image.new("RGB", (4, 2), "red").save(image)

            with patch.dict(os.environ, GGUF_ROOT=directory, LLAMA_SERVER=str(server)):
                model = manager.create_model("qwen38_27b_gguf")
                weights = root / model.spec.id / model.spec.revision
                weights.mkdir(parents=True)
                for filename in (model.spec.model_file, model.spec.projector_file):
                    (weights / filename).write_bytes(b"GGUF")
                request = ModelRequest("Decide", "Rules", image)
                config = GenerationConfig(max_tokens=32, temperature=0.3, top_p=0.8, top_k=5, seed=7)
                try:
                    model.load()
                    with self.assertRaisesRegex(RuntimeError, "503"):
                        model.generate(ModelRequest("Decide"), config)
                    _, text_payload = json.loads(server.with_suffix(".json").read_text())
                    self.assertEqual(text_payload["messages"], [
                        {"role": "user", "content": [{"type": "text", "text": "Decide"}]}
                    ])

                    result = model.generate(request, config)
                finally:
                    model.unload()

            pid, payload = json.loads(server.with_suffix(".json").read_text())
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)
            self.assertEqual(result.model_id, model.spec.id)
            self.assertEqual((result.text, result.input_tokens, result.output_tokens), ("WAIT", 23, 1))
            for name in ("max_tokens", "temperature", "top_p", "top_k", "seed"):
                self.assertEqual(payload[name], getattr(config, name))
            system, user = payload["messages"]
            self.assertEqual(system, {"role": "system", "content": "Rules"})
            self.assertEqual(user["role"], "user")
            picture, text = user["content"]
            self.assertEqual(text, {"type": "text", "text": "Decide"})
            self.assertEqual(picture["type"], "image_url")
            header, data = picture["image_url"]["url"].split(",")
            self.assertEqual(header, "data:image/png;base64")
            with Image.open(io.BytesIO(base64.b64decode(data))) as decoded:
                self.assertEqual(decoded.size, (4, 2))
                self.assertEqual(decoded.getpixel((0, 0)), (255, 0, 0))
