"""Download only the six explicitly selected, pinned GGUF artifact sets."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil

from .gguf_catalog import GGUF_MODELS


def sha256_file(path: Path) -> str:
    """Hash a file in bounded chunks without loading model weights into RAM."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_artifact(path: Path, artifact, *, deep: bool = True) -> dict:
    """Check expected bytes, GGUF magic and optionally the published SHA-256."""
    stat = path.stat()
    if stat.st_size != artifact.size:
        raise ValueError(f"Wrong size for {path}: {stat.st_size}, expected {artifact.size}")
    with path.open("rb") as source:
        if source.read(4) != b"GGUF":
            raise ValueError(f"Not a GGUF artifact: {path}")
    if deep and sha256_file(path) != artifact.sha256:
        raise ValueError(f"SHA-256 mismatch: {path}")
    return {"path": artifact.path, "size": stat.st_size,
            "sha256": artifact.sha256, "mtime_ns": stat.st_mtime_ns}


def download_model(spec, *, verify_only: bool = False) -> dict:
    """Resume exact Hub files and write a receipt only after every hash passes."""
    from huggingface_hub import hf_hub_download

    spec.directory.mkdir(parents=True, exist_ok=True)
    records = []
    for artifact in spec.files:
        target = spec.directory / artifact.path
        if not verify_only:
            print(f"Downloading {spec.id}: {artifact.path}", flush=True)
            target = Path(hf_hub_download(
                spec.repo_id, artifact.path, revision=spec.revision,
                local_dir=spec.directory,
            ))
        print(f"Verifying {spec.id}: {artifact.path}", flush=True)
        records.append(verify_artifact(target, artifact))
    receipt = {"repo_id": spec.repo_id, "revision": spec.revision,
               "quantization": spec.quantization, "files": records,
               "verified_at": datetime.now(timezone.utc).isoformat()}
    temporary = spec.directory / "download.json.tmp"
    temporary.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    temporary.replace(spec.directory / "download.json")
    print(f"Verified {spec.id}", flush=True)
    return receipt


def main(argv: list[str] | None = None) -> int:
    """Preview by default; --execute downloads, --verify-only checks offline."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", choices=tuple(GGUF_MODELS))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    specs = [GGUF_MODELS[key] for key in args.models or GGUF_MODELS]
    total = sum(file.size for spec in specs for file in spec.files)
    print(f"Selected {len(specs)} models, {total / 1e9:.2f} GB of exact artifacts")
    for spec in specs:
        print(f"{spec.id}: {spec.quantization}, {spec.repo_id}@{spec.revision}")
        print(f"  {spec.directory}")
    if not (args.execute or args.verify_only):
        print("Preview only. Use --execute to download or --verify-only to check.")
        return 0
    if args.execute:
        needed = sum(file.size for spec in specs for file in spec.files
                     if not (spec.directory / file.path).is_file())
        ancestor = specs[0].directory
        while not ancestor.exists():
            ancestor = ancestor.parent
        if shutil.disk_usage(ancestor).free < needed + 2 * 1024**3:
            raise RuntimeError(f"Insufficient disk space: need approximately {needed / 1e9:.1f} GB")
    failures = []
    for spec in specs:
        try:
            download_model(spec, verify_only=args.verify_only)
        except Exception as error:
            failures.append({"model": spec.id, "error": f"{type(error).__name__}: {error}"})
            print(f"Failed {spec.id}: {error}", flush=True)
    print(json.dumps({"selected": len(specs), "completed": len(specs) - len(failures),
                      "failures": failures}), flush=True)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
