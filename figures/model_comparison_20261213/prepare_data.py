"""Freeze request timings for the 189-sample comparison; never load a model."""

import csv
import json
import math
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(__file__).resolve().parent
REPORT = ROOT / "agents/reports/R-REPETITIONS-20261213"
sys.path.insert(0, str(ROOT / "src"))
from models_old.cuda_catalog import CUDA_MODELS
from models_old.gguf_catalog import GGUF_MODELS

NAMES = {
    "gemma4_26ba4b_gguf": "Gemma 4 26B-A4B",
    "qwen4_35ba3b_gguf": "Qwen4 35B-A3B",
    "gemma4_e4b_cuda": "Gemma 4 E4B",
    "gemma4_12b_cuda": "Gemma 4 12B",
    "internvl35_8b_cuda": "InternVL 3.5 8B",
    "muse_glimmer30b_gguf": "Muse Glimmer 30B",
    "mistral_small32_24b_gguf": "Mistral Small 3.2 24B",
    "qwen35_9b_cuda": "Qwen 3.5 9B",
    "qwen38_27b_gguf": "Qwen3.8 27B",
    "gemma4_e2b_cuda": "Gemma 4 E2B",
    "llava_onevision_7b_cuda": "LLaVA-OneVision 7B",
    "internvl35_2b_cuda": "InternVL 3.5 2B",
    "minicpm_v46_cuda": "MiniCPM-V 4.6",
    "ministral3_8b_cuda": "Ministral 3 8B",
    "qwen35_2b_cuda": "Qwen 3.5 2B",
    "internvl35_4b_cuda": "InternVL 3.5 4B",
    "qwen35_4b_cuda": "Qwen 3.5 4B",
    "ministral3_3b_cuda": "Ministral 3 3B",
}


def safetensor_parameters(model_id):
    """Count serialized scalar parameters from cached source headers only."""
    spec = CUDA_MODELS[model_id]
    cache = Path("/home/dellpro2/JonasK/cache/huggingface/hub")
    snapshot = (
        cache
        / ("models--" + spec.checkpoint.replace("/", "--"))
        / "snapshots"
        / spec.revision
    )
    count = 0
    files = list(snapshot.glob("*.safetensors"))
    if not files:
        raise FileNotFoundError(snapshot)
    for path in files:
        with path.open("rb") as stream:
            length = struct.unpack("<Q", stream.read(8))[0]
            header = json.loads(stream.read(length))
        count += sum(
            math.prod(v["shape"]) for k, v in header.items() if k != "__metadata__"
        )
    return count


def gguf_parameters(path):
    """Count GGUF tensor elements without reading or mapping their weights."""
    formats = {
        0: "B",
        1: "b",
        2: "H",
        3: "h",
        4: "I",
        5: "i",
        6: "f",
        7: "?",
        10: "Q",
        11: "q",
        12: "d",
    }
    with path.open("rb") as stream:

        def read(fmt):
            return struct.unpack("<" + fmt, stream.read(struct.calcsize("<" + fmt)))[0]

        def string():
            return stream.read(read("Q")).decode("utf-8", errors="replace")

        def skip(kind):
            if kind == 8:
                stream.seek(read("Q"), 1)
            elif kind == 9:
                item, length = read("I"), read("Q")
                if item in formats:
                    stream.seek(struct.calcsize("<" + formats[item]) * length, 1)
                else:
                    for _ in range(length):
                        skip(item)
            else:
                stream.seek(struct.calcsize("<" + formats[kind]), 1)

        assert stream.read(4) == b"GGUF"
        read("I")
        tensors, fields = read("Q"), read("Q")
        for _ in range(fields):
            string()
            skip(read("I"))
        count = 0
        for _ in range(tensors):
            string()
            dimensions = read("I")
            count += math.prod(read("Q") for _ in range(dimensions))
            read("I")
            read("Q")
        return count


def legend_metadata(model_id, result):
    """Describe actual stored loading policy, not a proposed configuration."""
    metadata = result["metadata"]
    load = metadata["load"]
    if model_id in CUDA_MODELS:
        count = safetensor_parameters(model_id)
        options = metadata["effective_load_options"]
        quant = "BF16" if options["quantization"] == "none" else "NF4 (4-bit) + DQ"
        tricks = "SDPA"
        if metadata["request"].get("assistant_prefill"):
            tricks += "; Think-Prefill"
        if model_id == "minicpm_v46_cuda":
            tricks += "; 16x-Downsampling"
        placement = []
    else:
        spec = GGUF_MODELS[model_id]
        count = sum(gguf_parameters(spec.directory / item.path) for item in spec.files)
        quant = load["quantization"]
        placement = load["placement_log"]
        tricks = "Auto-Fit CPU/GPU"
        command = load["command"]
        if "--no-mmproj-offload" in command:
            tricks += "; Vision auf CPU"
        if model_id == "qwen4_35ba3b_gguf":
            tricks += "; zus. Token-Tabelle"
        if metadata["request"].get("final_response_prefix"):
            tricks += "; Final-Prefill"
    return {
        "name": NAMES[model_id],
        "stored_parameters": count,
        "size": f"{count / 1e9:.2f}B ges.",
        "quantization": quant,
        "tricks": tricks,
        "placement_evidence": placement,
    }


def main():
    """Export only the frozen, paired text-plus-image comparison."""
    recall = json.loads((REPORT / "action_recall.json").read_text())
    summary = json.loads((REPORT / "metrics.json").read_text())
    sample_ids = set(recall["sample_ids"])
    assert len(sample_ids) == 189
    source = (
        ROOT / "samples/samples_text_and_one_image/20261118T185102_698286Z_1bbc272a"
    )
    batches = [recall["large_batch"], *recall["small_batches"]]
    rows, models, groups = [], {}, {}
    for scene in sorted(source.iterdir()):
        if not scene.is_dir():
            continue
        for sample in sorted(scene.iterdir()):
            if sample.name not in sample_ids:
                continue
            for run in sorted((sample / "llm_runs").iterdir()):
                if not any(run.name.startswith(batch + "_rep") for batch in batches):
                    continue
                for path in sorted(run.glob("models/*/*/result.json")):
                    model_id = path.parent.parent.name
                    if model_id not in NAMES:
                        continue
                    result = json.loads(path.read_text())
                    validation = json.loads(
                        path.with_name("validation.json").read_text()
                    )
                    row = next(
                        item
                        for item in validation["comparison"]
                        if item["field"] == "action"
                    )
                    assert validation["ground_truth_status"] == "complete"
                    assert (
                        math.isfinite(result["elapsed_s"]) and result["elapsed_s"] > 0
                    )
                    valid = (
                        validation["output_schema_valid"] and result["status"] == "ok"
                    )
                    prediction = (validation["parsed_output"] or {}).get("action")
                    rows.append(
                        {
                            "model_id": model_id,
                            "sample_id": sample.name,
                            "repeat": int(run.name.rsplit("_rep", 1)[1]),
                            "reference": row["expected"],
                            "prediction": prediction,
                            "valid": valid,
                            "correct": valid and prediction == row["expected"],
                            "elapsed_s": result["elapsed_s"],
                        }
                    )
                    groups.setdefault((model_id, sample.name), []).append(rows[-1])
                    if model_id not in models:
                        models[model_id] = legend_metadata(model_id, result)
    assert len(rows) == 189 * 18 * 5
    for group in groups.values():
        assert len(group) == 5
        assert {item["repeat"] for item in group} == set(range(1, 6))
        assert len({(v["reference"], v["prediction"], v["valid"]) for v in group}) == 1
    for model_id in models:
        selected = [r for r in rows if r["model_id"] == model_id]
        assert (
            sum(r["correct"] for r in selected)
            == summary["models"][model_id]["correct"]
        )
        assert (
            abs(
                sum(r["elapsed_s"] for r in selected) / 945
                - summary["models"][model_id]["mean_s"]
            )
            < 0.00006
        )
    document = {
        "sample_count": 189,
        "repetitions": 5,
        "source": str(source.relative_to(ROOT)),
        "batches": batches,
        "reference_counts": recall["reference_counts"],
        "models": models,
        "rows": rows,
        "fourth_panel": "CONSIDER_PASSING_LEFT: no jointly computed reference samples",
    }
    (OUTPUT / "plot_data.json").write_text(json.dumps(document, indent=2))
    with (OUTPUT / "inference_times.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(
        f"Validated {len(rows):,} requests, {len(models)} models, 189 paired samples."
    )
    for model_id, metadata in models.items():
        print(model_id, metadata["size"], metadata["quantization"], metadata["tricks"])


if __name__ == "__main__":
    main()
