"""Install the pinned official llama.cpp CUDA 12.8 runtime in an isolated folder."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tarfile
import urllib.request

from .download_large_models import sha256_file
from .gguf_catalog import ROOT


RUNTIME_TAG = "b13171"
SOURCE_COMMIT = "88405c1afe4557e6e90e078650d94d61a3a568aa"
SOURCE_SHA256 = "6d0d668d61d3fd223a78890ed6685cd412f3c118df8092ec5f45b9fea9c11759"
RUNTIME_ROOT = ROOT / "runs/large_models/runtime" / RUNTIME_TAG
ASSETS = {
    "llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz":
        "cf3216ad10c759152cefae78fd99ed06c3463a0fbe0ca90d03acf237cf666742",
    "cudart-llama-b13171-bin-ubuntu-cuda-12.8-x64.tar.gz":
        "ae71fc04fd352174d58f64280ffec8fef0b082e78abab54cf32b711581878699",
}


def build_source() -> Path:
    """Build the exact release for older glibc without changing system packages."""
    source = RUNTIME_ROOT / "source"
    archive = RUNTIME_ROOT / "source.tar.gz"
    if not (source / "CMakeLists.txt").is_file():
        url = f"https://codeload.github.com/ggml-org/llama.cpp/tar.gz/{SOURCE_COMMIT}"
        print(f"Downloading pinned source: {url}", flush=True)
        with urllib.request.urlopen(url, timeout=120) as remote, archive.open("wb") as target:
            while chunk := remote.read(8 * 1024 * 1024):
                target.write(chunk)
        if sha256_file(archive) != SOURCE_SHA256:
            raise ValueError("Pinned llama.cpp source archive SHA-256 mismatch")
        with tarfile.open(archive) as packed:
            packed.extractall(RUNTIME_ROOT, filter="data")
        (RUNTIME_ROOT / f"llama.cpp-{SOURCE_COMMIT}").rename(source)
    build = RUNTIME_ROOT / "build"
    cuda = Path(os.environ.get("GGUF_CUDA_ROOT", "/usr/local/cuda-12.8"))
    compiler = cuda / "bin/nvcc"
    if not compiler.is_file():
        raise FileNotFoundError(f"CUDA compiler missing: {compiler}; set GGUF_CUDA_ROOT")
    command = ["cmake", "-S", str(source), "-B", str(build),
               "-DCMAKE_BUILD_TYPE=Release", "-DGGML_CUDA=ON",
               "-DCMAKE_CUDA_ARCHITECTURES=120", f"-DCMAKE_CUDA_COMPILER={compiler}",
               f"-DLLAMA_BUILD_COMMIT={SOURCE_COMMIT}", "-DLLAMA_BUILD_NUMBER=13171",
               "-DLLAMA_BUILD_IS_DEV=OFF",
               "-DGGML_CCACHE=OFF",
               "-DCMAKE_C_COMPILER_LAUNCHER=", "-DCMAKE_CXX_COMPILER_LAUNCHER=",
               "-DCMAKE_CUDA_COMPILER_LAUNCHER=",
               "-DLLAMA_CURL=OFF", "-DLLAMA_BUILD_TESTS=OFF",
               "-DLLAMA_BUILD_EXAMPLES=OFF", "-DLLAMA_BUILD_SERVER=ON"]
    subprocess.run(command, check=True)
    subprocess.run(["cmake", "--build", str(build), "--target", "llama-server", "-j", "6"], check=True)
    server = build / "bin/llama-server"
    subprocess.run([str(server), "--version"], check=True)
    receipt = {"tag": RUNTIME_TAG, "source_commit": SOURCE_COMMIT,
               "source_sha256": sha256_file(archive), "build_command": command,
               "server": str(server.resolve()), "installation": "local CUDA source build"}
    (RUNTIME_ROOT / "runtime.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return server


def install(*, source: bool = False) -> Path:
    """Download and verify official archives; never alter system libraries."""
    RUNTIME_ROOT.mkdir(parents=True, exist_ok=True)
    if source:
        return build_source()
    for name, digest in ASSETS.items():
        archive = RUNTIME_ROOT / name
        if not archive.is_file() or sha256_file(archive) != digest:
            url = f"https://github.com/ggml-org/llama.cpp/releases/download/{RUNTIME_TAG}/{name}"
            print(f"Downloading {url}", flush=True)
            temporary = archive.with_suffix(".part")
            with urllib.request.urlopen(url, timeout=120) as source, temporary.open("wb") as target:
                while chunk := source.read(8 * 1024 * 1024):
                    target.write(chunk)
            if sha256_file(temporary) != digest:
                raise ValueError(f"Runtime SHA-256 mismatch: {name}")
            temporary.replace(archive)
        with tarfile.open(archive) as source:
            source.extractall(RUNTIME_ROOT, filter="data")
    servers = list((RUNTIME_ROOT / f"llama-{RUNTIME_TAG}").glob("llama-server"))
    if len(servers) != 1:
        raise RuntimeError(f"Expected exactly one llama-server, found {servers}")
    usable = subprocess.run([str(servers[0]), "--version"], capture_output=True, text=True)
    if usable.returncode:
        print("Prebuilt runtime is incompatible with this host; building the same pinned source.", flush=True)
        return build_source()
    receipt = {"tag": RUNTIME_TAG, "archives": ASSETS,
               "server": str(servers[0].resolve())}
    (RUNTIME_ROOT / "runtime.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Runtime installed: {servers[0]}", flush=True)
    return servers[0]


def main() -> None:
    """Print the pinned installation plan unless --execute is explicitly supplied."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--source", action="store_true", help="Build pinned CUDA source for older glibc")
    args = parser.parse_args()
    print(f"llama.cpp {RUNTIME_TAG}, CUDA 12.8, Linux x86_64 -> {RUNTIME_ROOT}")
    if args.execute:
        install(source=args.source)


if __name__ == "__main__":
    main()
