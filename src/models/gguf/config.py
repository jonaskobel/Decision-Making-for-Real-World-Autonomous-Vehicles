"""Find locally installed llama.cpp and the project's pinned GGUF files."""

import json
import os
from pathlib import Path
import shutil

from .catalog import GGUFModel

ROOT = Path(__file__).resolve().parents[3] / "runs" / "large_models"


def model_directory(spec: GGUFModel) -> Path:
    """Locate a downloaded revision and check all required files before startup."""
    root = Path(os.environ.get("GGUF_ROOT", ROOT / "weights")).expanduser()
    directory = root / spec.id / spec.revision
    for name in (spec.model_file, spec.projector_file):
        if name and not (directory / name).is_file():
            raise FileNotFoundError(f"Missing local GGUF file: {directory / name}")
    return directory


def server_executable() -> Path:
    """Use LLAMA_SERVER, the project's runtime receipt, or llama-server on PATH."""
    executable = os.environ.get("LLAMA_SERVER")
    receipt = ROOT / "runtime" / "b13171" / "runtime.json"
    if not executable and receipt.is_file():
        executable = json.loads(receipt.read_text())["server"]

    path = shutil.which(os.path.expanduser(executable or "llama-server"))
    if not path:
        raise FileNotFoundError("Set LLAMA_SERVER to the local llama-server executable")
    return Path(path).resolve()
