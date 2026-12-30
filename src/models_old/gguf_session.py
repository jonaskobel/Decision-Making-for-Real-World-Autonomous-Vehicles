"""Own a local llama.cpp process through the existing pipeline session contract."""

import base64
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import time
import urllib.error
import urllib.request
from uuid import uuid4

from PIL import Image

from llm_pipeline_old.config import ModelConfig
from llm_pipeline_old.inference.cuda import request_arguments
from .download_large_models import verify_artifact
from .install_gguf_runtime import RUNTIME_ROOT
from .gguf_catalog import GGUF_MODELS, ROOT


class GGUFSession:
    """Load one pinned artifact set, generate serial requests and release it.

    Inference is offline. The owned server listens on loopback with an ephemeral
    port and per-session key. Explicit auto-fit may place language layers on CPU;
    its actual placement is captured in the persistent server log and metadata.
    """

    def __init__(self, config: ModelConfig):
        """Validate settings without loading a model, spawning or downloading."""
        self.config = config
        self.spec = GGUF_MODELS[config.id]
        self.model_id = (
            f"{self.spec.repo_id}@{self.spec.revision}/{self.spec.model_file}"
        )
        defaults = ModelConfig(id=config.id)
        unused = (
            "quantization",
            "dtype",
            "device",
            "attn_implementation",
            "local_files_only",
            "cache_dir",
            "trust_remote_code",
            "bnb_double_quant",
            "max_image_tiles",
            "downsample_mode",
        )
        for name in unused:
            if getattr(config, name) != getattr(defaults, name):
                raise ValueError(
                    f"{name} is not a GGUF override; artifacts/profile are pinned in gguf_catalog.py"
                )
        if config.checkpoint not in (None, self.spec.repo_id):
            raise ValueError("GGUF checkpoint must match the pinned catalog repository")
        if config.revision not in (None, self.spec.revision):
            raise ValueError("GGUF revision must match the pinned catalog revision")
        self.context_size = config.max_input_tokens + config.max_tokens
        self._process = None
        self._log = None
        self._log_path = None
        self._key = secrets.token_hex(24)
        self._url = None
        self._http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._load_metadata = {}
        self._last_request = {}

    def _local_files(self) -> None:
        """Require verified artifacts and detect replacements since download."""
        receipt_path = self.spec.directory / "download.json"
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise RuntimeError(
                "Download/verify first: python -m models.download_large_models --execute"
            ) from error
        if (
            receipt.get("revision") != self.spec.revision
            or receipt.get("repo_id") != self.spec.repo_id
        ):
            raise ValueError("Download receipt does not match the pinned model")
        records = {record["path"]: record for record in receipt.get("files", [])}
        for artifact in self.spec.files:
            current = verify_artifact(
                self.spec.directory / artifact.path, artifact, deep=False
            )
            if current != records.get(artifact.path):
                raise ValueError(
                    f"Artifact changed; run --verify-only: {artifact.path}"
                )

    def _executable(self) -> Path:
        """Resolve an explicitly selected executable or the isolated runtime."""
        override = os.environ.get("LLAMA_SERVER")
        if override:
            path = Path(override).expanduser().resolve()
        else:
            try:
                receipt = json.loads((RUNTIME_ROOT / "runtime.json").read_text())
                path = Path(receipt["server"])
            except (OSError, ValueError, KeyError) as error:
                raise RuntimeError(
                    "Install runtime first: python -m models.install_gguf_runtime --execute"
                ) from error
        if not path.is_file() or not os.access(path, os.X_OK):
            raise FileNotFoundError(f"llama-server is not executable: {path}")
        return path

    def _command(self, executable: Path, port: int) -> list[str]:
        """Bound context/output and make CPU placement policy explicit."""
        command = [
            str(executable),
            "--model",
            str(self.spec.directory / self.spec.model_file),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--api-key",
            self._key,
            "--alias",
            self.config.id,
            "--ctx-size",
            str(self.context_size),
            "--parallel",
            "1",
            "--batch-size",
            "256",
            "--ubatch-size",
            "128",
            "--fit",
            "on",
            "--fit-target",
            "1024",
            "--jinja",
            "--no-webui",
            "--log-verbosity",
            "4",
            "--no-context-shift",
            "--reasoning-format",
            "deepseek",
            "--reasoning",
            "on" if self.config.enable_thinking else "off",
            "--reasoning-budget",
            str(
                self.config.thinking_budget
                if self.config.enable_thinking
                and self.config.thinking_budget is not None
                else (-1 if self.config.enable_thinking else 0)
            ),
        ]
        if self.spec.projector_file:
            command.extend(
                ["--mmproj", str(self.spec.directory / self.spec.projector_file)]
            )
        command.extend(self.spec.extra_args)
        return command

    def _request(
        self, endpoint: str, payload: dict | None = None, *, timeout: float = 600
    ) -> dict:
        """Use only the session's authenticated loopback endpoint, without proxies."""
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self._url + endpoint,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self._key,
            },
        )
        try:
            with self._http.open(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            detail = error.read(4000).decode("utf-8", errors="replace")
            raise RuntimeError(
                f"llama-server {endpoint}: HTTP {error.code}: {detail}"
            ) from error

    def load(self) -> None:
        """Start and health-check only this session's local process."""
        if self._process is not None:
            raise RuntimeError("Session already loaded")
        self._local_files()
        executable = self._executable()
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        self._url = f"http://127.0.0.1:{port}"
        log_root = ROOT / "runs/large_models/logs"
        log_root.mkdir(parents=True, exist_ok=True)
        self._log_path = log_root / f"{self.config.id}-{uuid4().hex}.log"
        command = self._command(executable, port)
        env = os.environ.copy()
        env["HF_HUB_OFFLINE"] = "1"
        libraries = [str(executable.parent), str(executable.parent.parent)]
        env["LD_LIBRARY_PATH"] = os.pathsep.join(
            libraries + [env.get("LD_LIBRARY_PATH", "")]
        )
        version = subprocess.run(
            [str(executable), "--version"],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        self._log = self._log_path.open("wb")
        safe_command = [
            "<session-key>" if item == self._key else item for item in command
        ]
        self._load_metadata = {
            "repo_id": self.spec.repo_id,
            "revision": self.spec.revision,
            "quantization": self.spec.quantization,
            "artifacts": [file.path for file in self.spec.files],
            "runtime_version": (version.stdout + version.stderr).strip(),
            "command": safe_command,
            "context_size": self.context_size,
            "placement_policy": "auto-fit with 1024 MiB GPU reserve; CPU offloading permitted",
            "server_log": str(self._log_path),
            "loaded_at": datetime.now(timezone.utc).isoformat(),
        }
        if not os.environ.get("LLAMA_SERVER"):
            self._load_metadata["runtime_receipt"] = json.loads(
                (RUNTIME_ROOT / "runtime.json").read_text()
            )
        try:
            self._process = subprocess.Popen(
                command,
                stdout=self._log,
                stderr=subprocess.STDOUT,
                env=env,
                start_new_session=True,
            )
            deadline = time.monotonic() + 600
            while time.monotonic() < deadline:
                if self._process.poll() is not None:
                    raise RuntimeError(
                        f"llama-server exited {self._process.returncode}: {self._log_tail()}"
                    )
                try:
                    healthy = self._request("/health", timeout=2).get("status") == "ok"
                except (OSError, RuntimeError):
                    healthy = False
                if healthy:
                    self._load_metadata["properties"] = self._request(
                        "/props", timeout=10
                    )
                    self._load_metadata["placement_log"] = self._placement_log()
                    return
                time.sleep(0.25)
            raise TimeoutError(f"Model load timed out: {self._log_tail()}")
        except BaseException:
            self.unload()
            raise

    def _log_tail(self) -> str:
        """Return bounded diagnostics while keeping full logs outside results."""
        if self._log_path is None:
            return "No server log"
        with self._log_path.open("rb") as source:
            source.seek(max(0, self._log_path.stat().st_size - 12000))
            return source.read().decode("utf-8", errors="replace")

    def _placement_log(self) -> list[str]:
        """Keep the server's actual GPU/CPU buffer and layer-placement evidence."""
        with self._log_path.open(encoding="utf-8", errors="replace") as source:
            return [
                line.rstrip()
                for line in source
                if any(
                    term in line.lower()
                    for term in ("offload", "buffer size", "model size", "fit:")
                )
            ][-128:]

    def _messages(self, prompt) -> list[dict]:
        """Separate saved system instructions and encode at most one RGB image."""
        if prompt.image is not None and not self.spec.supports_images:
            raise ValueError(
                f"{self.config.id} supports text only; use large_models_text.yaml"
            )
        text, kwargs = request_arguments(prompt)
        messages = []
        if "system_prompt" in kwargs:
            messages.append({"role": "system", "content": kwargs["system_prompt"]})
        content = [{"type": "text", "text": text}]
        if prompt.image is not None:
            with Image.open(prompt.image) as original:
                image = original.convert("RGB")
            try:
                image.thumbnail(
                    (self.config.image_max_edge, self.config.image_max_edge),
                    Image.Resampling.LANCZOS,
                )
                buffer = io.BytesIO()
                image.save(buffer, format="PNG")
                encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
                content.insert(
                    0,
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64," + encoded},
                    },
                )
                self._last_request["image_size"] = list(image.size)
            finally:
                image.close()
        messages.append({"role": "user", "content": content})
        return messages

    def generate(self, prompt):
        """Generate schema-constrained output; expose errors instead of truncation."""
        if self._process is None or self._process.poll() is not None:
            raise RuntimeError("Session is not loaded")
        self._last_request = {"image_attached": prompt.image is not None}
        messages = self._messages(prompt)
        template_args = {"enable_thinking": self.config.enable_thinking}
        payload = {
            "model": self.config.id,
            "messages": messages,
            "stream": False,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "top_p": self.config.top_p,
            "top_k": self.config.top_k,
            "repeat_penalty": self.config.repetition_penalty,
            "seed": self.config.seed,
            "min_p": 0.0,
            "cache_prompt": False,
            "n_keep": -1,
            "chat_template_kwargs": template_args,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "scene_decision",
                    "strict": True,
                    "schema": prompt.response_schema,
                },
            },
        }
        _, constraints = request_arguments(prompt)
        allowed = constraints.get("allowed_responses")
        if allowed and not self.config.enable_thinking:
            # Match the existing CUDA finite-action contract. A general JSON
            # grammar also permits unbounded whitespace around these values.
            payload.pop("response_format")
            payload["grammar"] = "root ::= " + " | ".join(
                json.dumps(response, ensure_ascii=False) for response in allowed
            )
            if self.spec.final_response_prefix:
                # Muse/GPT-OSS emit a recipient/channel header after the saved
                # generation prompt. Their native parser consumes that header.
                payload["grammar"] = (
                    "root ::= "
                    + json.dumps(self.spec.final_response_prefix)
                    + " answer\n"
                    + payload["grammar"].replace("root ::=", "answer ::=", 1)
                )
            self._last_request["allowed_responses"] = list(allowed)
            self._last_request["final_response_prefix"] = (
                self.spec.final_response_prefix
            )
        # This pinned runtime counts expanded image tokens through libmtmd,
        # using exactly the same message/template processing as generation.
        count = self._request("/v1/chat/completions/input_tokens", payload)[
            "input_tokens"
        ]
        if type(count) is not int or count < 0:
            raise ValueError("Invalid expanded token count returned by llama-server")
        self._last_request["input_tokens"] = count
        if count > self.config.max_input_tokens:
            raise ValueError(
                f"Expanded prompt exceeds max_input_tokens={self.config.max_input_tokens}; not truncated"
            )
        answer = self._request("/v1/chat/completions", payload)
        choice = answer["choices"][0]
        self._last_request.update(
            usage=answer.get("usage", {}),
            timings=answer.get("timings", {}),
            finish_reason=choice.get("finish_reason"),
            reasoning_content=choice["message"].get("reasoning_content"),
            truncated=answer.get("truncated", False),
        )
        expanded = answer.get("usage", {}).get("prompt_tokens", count)
        if expanded > self.config.max_input_tokens or answer.get("truncated", False):
            raise ValueError(
                "Expanded image/text prompt exceeded input limit; output rejected"
            )
        text = choice["message"].get("content")
        self._last_request["final_content"] = text
        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                "Model produced no final answer within the configured token budget"
            )
        if self._last_request.get("allowed_responses") and text not in allowed:
            raise ValueError(
                "Server returned content outside the finite action grammar"
            )
        yield text

    @property
    def metadata(self) -> dict:
        """Return actual runtime identity, placement and latest request metrics."""
        return {
            "backend": "llama_cpp_local",
            "experiment_model_id": self.config.id,
            "load": self._load_metadata,
            "request": self._last_request,
        }

    def unload(self) -> None:
        """Stop only the owned child; always close its log after partial failures."""
        try:
            if self._process is not None and self._process.poll() is None:
                self._process.terminate()
                try:
                    self._process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait(timeout=15)
        finally:
            self._process = None
            if self._log is not None:
                self._log.close()
                self._log = None
