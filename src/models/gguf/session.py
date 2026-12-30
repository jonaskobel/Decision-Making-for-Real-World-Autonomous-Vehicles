"""Run a pinned GGUF model in a local llama.cpp process."""

from http.client import HTTPConnection
import json
import os
import secrets
import socket
import subprocess
from time import monotonic, perf_counter, sleep

from ..types import GenerationConfig, ModelRequest, ModelResult
from .catalog import GGUFModel
from .config import model_directory, server_executable


class GGUFSession:
    """Own one local llama-server while processing the model's requests."""

    def __init__(self, spec: GGUFModel):
        """Store the file selection without starting a process."""
        self.spec = spec
        self.process = None

    def load(self) -> None:
        """Start the server on loopback and wait until the weights are ready."""
        if self.process is not None:
            raise RuntimeError("Model is already loaded")

        directory = model_directory(self.spec)
        server = server_executable()
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            self.port = reservation.getsockname()[1]

        self.key = secrets.token_hex(24)
        command = [
            str(server),
            "--model",
            str(directory / self.spec.model_file),
            "--alias",
            self.spec.id,
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "--api-key",
            self.key,
            "--no-webui",
            "--parallel",
            "1",
            "--ctx-size",
            "10240",
            "--no-context-shift",
            "--fit",
            "on",
            "--jinja",
            "--reasoning",
            "off",
            "--reasoning-budget",
            "0",
        ]
        if self.spec.projector_file:
            command.extend(["--mmproj", str(directory / self.spec.projector_file)])

        # The project's CUDA runtime ships shared libraries beside the executable.
        env = os.environ.copy()
        libraries = [str(server.parent), str(server.parent.parent)]
        if env.get("LD_LIBRARY_PATH"):
            libraries.append(env["LD_LIBRARY_PATH"])
        env["LD_LIBRARY_PATH"] = os.pathsep.join(libraries)
        self.process = subprocess.Popen(command, env=env)

        try:
            deadline = monotonic() + 600
            while monotonic() < deadline:
                if self.process.poll() is not None:
                    raise RuntimeError(
                        f"llama-server exited with code {self.process.returncode}"
                    )
                try:
                    if self._server_is_ready():
                        return
                except (ConnectionError, TimeoutError):
                    pass  # The process can still be initializing its HTTP server.
                sleep(0.25)
            raise TimeoutError(f"Timed out loading {self.spec.id}")
        except BaseException:
            self.unload()
            raise

    def generate(self, request: ModelRequest, config: GenerationConfig) -> ModelResult:
        """Send one local chat request and return the final text and usage."""

        if self.process is None or self.process.poll() is not None:
            raise RuntimeError("Load the model before generating")

        if request.image is not None and not self.spec.projector_file:
            raise ValueError(f"{self.spec.id} only supports text")

        start = perf_counter()

        payload = {
            "model": self.spec.id,
            "messages": request.messages(),
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "top_k": config.top_k,
            "seed": config.seed,
            "min_p": 0.0,
            "chat_template_kwargs": {"enable_thinking": False},
            "stream": False,
        }

        response = self._send_generation_request(payload)
        if response.get("truncated"):
            raise ValueError("llama-server exceeded the model context window")

        text = response["choices"][0]["message"]["content"]
        usage = response.get("usage", {})
        inference_time_s = perf_counter() - start

        return ModelResult(
            model_id=self.spec.id,
            text=text,
            inference_time_s=inference_time_s,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )

    def unload(self) -> None:
        """Stop only this model's child process, including after a failed load."""

        if self.process is None:
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=15)

        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=15)

        self.process = None

    def _server_is_ready(self) -> bool:
        """Check whether llama-server has finished loading the model."""
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        headers = {"Authorization": f"Bearer {self.key}"}
        try:
            connection.request("GET", "/health", headers=headers)
            response = connection.getresponse()
            if response.status == 503:
                return False
            if response.status != 200:
                detail = response.read(500).decode(errors="replace")
                raise RuntimeError(
                    f"Health check failed: HTTP {response.status}: {detail}"
                )

            server_status = json.load(response)
            return server_status.get("status") == "ok"
        finally:
            connection.close()

    def _send_generation_request(self, payload: dict) -> dict:
        """Send a chat completion request and return the decoded server response."""
        connection = HTTPConnection("127.0.0.1", self.port, timeout=600)
        headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        }
        try:
            request_body = json.dumps(payload)
            connection.request(
                "POST",
                "/v1/chat/completions",
                body=request_body,
                headers=headers,
            )
            response = connection.getresponse()
            if response.status != 200:
                detail = response.read(500).decode(errors="replace")
                raise RuntimeError(
                    f"Generation failed: HTTP {response.status}: {detail}"
                )

            return json.load(response)
        finally:
            connection.close()
