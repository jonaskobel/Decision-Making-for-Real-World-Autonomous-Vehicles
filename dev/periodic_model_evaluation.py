"""Evaluate frozen periodic model answers against current sample-local labels.

This module only reads artifacts. Missing/invalid answers remain in the expected
request matrix; repeats are not independent events and never select a best run.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from llm_pipeline_old.prompting.formatting import json_text
from llm_pipeline_old.prompting.loaders import ActionSetLoader
from llm_pipeline_old.types import PreparedPrompt
from llm_pipeline_old.validation import ground_truth_status, parse_output, schema_errors


class _Files:
    """Record exact hashes of read files without retaining large provenance blobs."""

    def __init__(self):
        """Create an empty read ledger; no source file is opened or written."""
        self.hashes = {}

    def read(self, path: Path) -> bytes:
        """Read bytes and fail if a previously read source changed during loading."""
        path = Path(path).resolve()
        value = path.read_bytes()
        digest = hashlib.sha256(value).hexdigest()
        previous = self.hashes.setdefault(str(path), digest)
        if previous != digest:
            raise ValueError(f"Source changed while loading: {path}")
        return value

    def json(self, path: Path) -> dict:
        """Read one JSON mapping, preserving its raw-byte hash in the ledger."""
        document = json.loads(self.read(path))
        if not isinstance(document, dict):
            raise ValueError(f"Expected JSON mapping: {path}")
        return document


def _finite_duration(value: object) -> float:
    """Return a known nonnegative duration, otherwise NaN rather than invented zero."""
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        return float("nan")
    return float(value) if math.isfinite(value) and value >= 0 else float("nan")


def _annotation(
    path: Path, sample_id: str, actions, files: _Files
) -> tuple[str, dict | None]:
    """Validate one current or archived annotation using the existing contract."""
    if not path.exists():
        return "missing", None
    try:
        document = yaml.safe_load(files.read(path))
        if not isinstance(document, dict):
            return "invalid", None
        prompt = PreparedPrompt(
            sample_id,
            "evaluation",
            "",
            None,
            actions.document["response_schema"],
            {"action_set": actions.reference},
        )
        status, _ = ground_truth_status(document, prompt)
        return status, document
    except (ValueError, yaml.YAMLError):
        return "invalid", None


def _scan(samples: pd.DataFrame, files: _Files) -> tuple[dict, pd.DataFrame]:
    """Index prepared repeat roots and describe all experiments before selection."""
    experiments, runs = {}, {}
    for sample in samples.to_dict("records"):
        for prepared_path in sorted(
            (Path(sample["sample_dir"]) / "llm_runs").glob("*/prepared.json")
        ):
            prepared = files.json(prepared_path)
            context_path = prepared_path.parent / "repeat_context.json"
            if not context_path.exists():
                raise ValueError(
                    f"Prepared run lacks repeat_context.json: {prepared_path.parent}"
                )
            context = files.json(context_path)
            experiment = context["experiment_id"]
            repeat = context["repeat_index"]
            n_runs = context["n_runs"]
            if (
                type(repeat) is not int
                or type(n_runs) is not int
                or n_runs < 1
                or not 1 <= repeat <= n_runs
            ):
                raise ValueError(f"Invalid repetition metadata: {context_path}")
            key = (experiment, sample["sample_key"], repeat)
            if key in runs:
                raise ValueError(f"Duplicate experiment/sample/repeat: {key}")
            runs[key] = (prepared_path.parent, prepared, context)
            info = experiments.setdefault(
                experiment,
                {
                    "experiment_id": experiment,
                    "n_prepared_runs": 0,
                    "sample_keys": set(),
                    "series_keys": set(),
                    "models_set": set(),
                    "variants_set": set(),
                    "repeats_set": set(),
                    "n_runs_set": set(),
                },
            )
            info["n_prepared_runs"] += 1
            info["sample_keys"].add(sample["sample_key"])
            info["series_keys"].add(sample["series_key"])
            info["models_set"].update(model["id"] for model in prepared["models"])
            info["variants_set"].update(
                variant["id"] for variant in prepared["variants"]
            )
            info["repeats_set"].add(repeat)
            info["n_runs_set"].add(n_runs)
    inventory = []
    for info in experiments.values():
        inventory.append(
            {
                "experiment_id": info["experiment_id"],
                "n_prepared_runs": info["n_prepared_runs"],
                "n_samples": len(info["sample_keys"]),
                "n_series": len(info["series_keys"]),
                "models": tuple(sorted(info["models_set"])),
                "variants": tuple(sorted(info["variants_set"])),
                "repeat_indices": tuple(sorted(info["repeats_set"])),
                "declared_n_runs": tuple(sorted(info["n_runs_set"])),
            }
        )
    return runs, pd.DataFrame(inventory)


def _bound_prompt(
    sample: dict,
    root: Path,
    prepared: dict,
    context: dict,
    variant_id: str,
    actions,
    files: _Files,
    current_data: dict,
    current_manifest: dict,
) -> dict:
    """Check frozen sample, identity, exact prompt text and response contract."""
    errors = []
    if (
        prepared.get("sample_id") != sample["sample_id"]
        or prepared.get("run_id") != root.name
        or root.name
        != f"{context.get('experiment_id')}_rep{context.get('repeat_index'):03d}"
        or context.get("sample_id") != sample["sample_id"]
        or context.get("scene_id") != sample["scene_id"]
        or type(context.get("decision_time_ns")) is not int
        or context.get("decision_time_ns") != int(sample["decision_time_ns"])
    ):
        errors.append("Prepared/repeat identity or decision timestamp mismatch")
    frozen = files.json(root / "sample_data.json")
    manifest = files.json(root / "source_manifest.json")
    if frozen != current_data or manifest != current_manifest:
        errors.append("Frozen input snapshot differs from current sample")
    directory = root / "prompts" / variant_id
    provenance = files.json(directory / "provenance.json")
    schema = files.json(directory / "response_schema.json")
    prompt_bytes = files.read(directory / "prompt.txt")
    text = prompt_bytes.decode("utf-8")
    prompt_hash = hashlib.sha256(prompt_bytes).hexdigest()
    if prompt_hash != provenance.get("prompt_sha256"):
        errors.append("Saved prompt bytes do not match provenance hash")
    if (
        provenance.get("action_set") != actions.reference
        or schema != actions.document["response_schema"]
    ):
        errors.append(
            "Saved response contract/action-set differs from evaluation contract"
        )
    variant = next((v for v in prepared["variants"] if v["id"] == variant_id), None)
    if variant is None or variant.get("action_set") != actions.reference:
        errors.append("Prepared variant/action-set mismatch")
    attached = provenance.get("include_image")
    if type(attached) is not bool:
        errors.append("Missing boolean include_image provenance")
    if (
        variant is not None
        and "include_image" in variant
        and variant["include_image"] != attached
    ):
        errors.append("Prepared variant/image provenance mismatch")
    if attached:
        image = root / "camera.jpg"
        if (
            provenance.get("image_sha256") != sample.get("image_sha256")
            or not image.is_file()
        ):
            errors.append(
                "Image provenance differs from current image or frozen image is missing"
            )
        elif hashlib.sha256(files.read(image)).hexdigest() != provenance.get(
            "image_sha256"
        ):
            errors.append("Frozen image bytes do not match provenance hash")
    hash_data = {
        **frozen,
        "camera": {**frozen.get("camera", {}), "attached_to_prompt": attached},
    }
    if hashlib.sha256(json_text(hash_data).encode()).hexdigest() != provenance.get(
        "sample_data_sha256"
    ):
        errors.append("Prompt sample-data provenance hash mismatch")
    return {
        "binding_errors": tuple(errors),
        "prompt_chars": len(text),
        "prompt_sha256": prompt_hash,
        "schema": schema,
        "input_signature": (
            prompt_hash,
            provenance.get("image_sha256"),
            provenance.get("sample_data_sha256"),
        ),
    }


def _result(
    root: Path,
    model: str,
    variant: str,
    schema: dict,
    files: _Files,
    expected_generation: dict | None = None,
) -> dict:
    """Read one raw response; errors and invalid schema stay explicit requests."""
    path = root / "models" / model / variant / "result.json"
    row = {
        "model_id": None,
        "result_path": str(path),
        "result_sha256": None,
        "raw_text": None,
        "prediction": None,
        "elapsed_s": float("nan"),
        "output_status": "missing",
        "output_errors": (),
    }
    if not path.exists():
        return row
    try:
        document = files.json(path)
        row.update(
            model_id=document.get("model_id"),
            result_sha256=files.hashes[str(path.resolve())],
            raw_text=document.get("raw_text"),
            elapsed_s=_finite_duration(document.get("elapsed_s")),
        )
        generation = document.get("generation", {})
        if (
            not isinstance(generation, dict)
            or generation.get("id", model) != model
            or (
                "generation" in document
                and expected_generation is not None
                and generation != expected_generation
            )
        ):
            row.update(
                output_status="incompatible",
                output_errors=("Result model configuration mismatch",),
            )
            return row
        if document.get("status") != "ok":
            row.update(
                output_status="error",
                output_errors=(str(document.get("error") or "Generation was not ok"),),
            )
            return row
        if not isinstance(row["raw_text"], str):
            row.update(
                output_status="invalid", output_errors=("raw_text is not a string",)
            )
            return row
        parsed, errors = parse_output(row["raw_text"])
        if parsed is not None:
            errors.extend(schema_errors(parsed, schema))
        if errors:
            row.update(output_status="invalid", output_errors=tuple(errors))
        else:
            row.update(output_status="valid", prediction=parsed["action"])
    except (ValueError, TypeError, KeyError) as error:
        row.update(output_status="invalid", output_errors=(str(error),))
    return row


def load_model_evaluation(
    samples: pd.DataFrame,
    action_file: Path,
    experiment_id: str | None = None,
    variant_id: str = "readable_scene_single_line",
) -> dict[str, pd.DataFrame]:
    """Read one explicitly bound repeated experiment against current annotations.

    Args: samples is the periodic loader table; action_file selects its contract.
        experiment_id may be omitted only for a single saved experiment. variant_id
        selects one saved prompt variant, never a rerendered/current template.
    Returns: requests (expected sample × repeat × model including missing cells),
        experiments inventory, deduplicated startups and exact file-hash integrity.
        correct is unknown for unscorable current GT; unusable answers count wrong
        when GT is complete. elapsed_s excludes startup and remains measured even
        when output formatting is invalid. No source is written or model invoked.
    Raises: ValueError for ambiguous cohorts, inconsistent model/repeat settings,
        duplicate request keys, or no saved experiment. Artifact binding failures
        remain incompatible rows rather than usable predictions.
    """
    if samples.empty or not samples["sample_key"].is_unique:
        raise ValueError("Evaluation requires nonempty unique sample keys")
    files = _Files()
    action_file = Path(action_file).resolve()
    actions = ActionSetLoader(action_file.parent).load(action_file.stem)
    files.read(action_file)
    runs, experiments = _scan(samples, files)
    ids = experiments["experiment_id"].tolist() if not experiments.empty else []
    if experiment_id is None:
        if len(ids) != 1:
            raise ValueError(f"Choose exactly one experiment_id; available: {ids}")
        experiment_id = ids[0]
    if experiment_id not in ids:
        raise ValueError(f"Unknown experiment_id {experiment_id}; available: {ids}")
    selected = {key: value for key, value in runs.items() if key[0] == experiment_id}
    configurations = {json_text(value[1]["models"]) for value in selected.values()}
    repeat_counts = {value[2]["n_runs"] for value in selected.values()}
    variant_configs = {
        json_text(
            next((v for v in value[1]["variants"] if v["id"] == variant_id), None)
        )
        for value in selected.values()
    }
    if len(configurations) != 1 or len(repeat_counts) != 1 or len(variant_configs) != 1:
        raise ValueError(
            "Selected experiment mixes model, variant or repeat configurations"
        )
    model_configs = json.loads(next(iter(configurations)))
    models = [model["id"] for model in model_configs]
    model_by_id = {model["id"]: model for model in model_configs}
    if not models or len(set(models)) != len(models):
        raise ValueError("Expected model identifiers must be nonempty and unique")
    if next(iter(variant_configs)) == "null":
        raise ValueError(f"Unknown variant_id: {variant_id}")
    n_runs = next(iter(repeat_counts))
    requests, startup_rows = [], {}
    for sample in samples.to_dict("records"):
        directory = Path(sample["sample_dir"])
        current_data = files.json(directory / "sample_data.json")
        current_manifest = files.json(directory / "manifest.json")
        gt_status, truth = _annotation(
            directory / "ground_truth.yaml", sample["sample_id"], actions, files
        )
        truth_action = truth["expected"]["action"] if gt_status == "complete" else None
        for repeat in range(1, n_runs + 1):
            item = selected.get((experiment_id, sample["sample_key"], repeat))
            root = (
                directory / "llm_runs" / f"{experiment_id}_rep{repeat:03d}"
                if item is None
                else item[0]
            )
            binding = {
                "binding_errors": (),
                "prompt_chars": float("nan"),
                "prompt_sha256": None,
                "schema": actions.document["response_schema"],
                "input_signature": None,
            }
            saved_status = "missing"
            if item is not None:
                root, prepared, context = item
                try:
                    binding = _bound_prompt(
                        sample,
                        root,
                        prepared,
                        context,
                        variant_id,
                        actions,
                        files,
                        current_data,
                        current_manifest,
                    )
                except (OSError, ValueError, TypeError, KeyError) as error:
                    binding["binding_errors"] = (str(error),)
                saved_status, _ = _annotation(
                    root / "ground_truth.yaml", sample["sample_id"], actions, files
                )
                for path in root.glob("startup_*.json"):
                    startup = files.json(path)
                    session_id = startup["startup_session_id"]
                    value = {
                        **startup,
                        "series_key": sample["series_key"],
                        "model": startup.get("model_config_id"),
                        "startup_path": str(path),
                        "startup_s": _finite_duration(startup.get("startup_s")),
                    }
                    if session_id in startup_rows and startup_rows[session_id] != value:
                        raise ValueError(f"Conflicting startup session: {session_id}")
                    startup_rows[session_id] = value
            for model in models:
                result = (
                    _result(
                        root,
                        model,
                        variant_id,
                        binding["schema"],
                        files,
                        model_by_id[model],
                    )
                    if item
                    else {
                        "model_id": None,
                        "result_path": str(
                            root / "models" / model / variant_id / "result.json"
                        ),
                        "result_sha256": None,
                        "raw_text": None,
                        "prediction": None,
                        "elapsed_s": float("nan"),
                        "output_status": "missing",
                        "output_errors": (),
                    }
                )
                if binding["binding_errors"]:
                    result.update(
                        output_status="incompatible",
                        prediction=None,
                        output_errors=binding["binding_errors"]
                        + result["output_errors"],
                    )
                row = {
                    **sample,
                    **result,
                    "model": model,
                    "experiment_id": experiment_id,
                    "run_id": root.name,
                    "repeat_index": repeat,
                    "variant_id": variant_id,
                    "truth_action": truth_action,
                    "gt_valid": gt_status == "complete",
                    "ground_truth_status": gt_status,
                    "action": truth_action,
                    "saved_gt_status": saved_status,
                    "repeat_count_expected": n_runs,
                    "prompt_chars": binding["prompt_chars"],
                    "prompt_sha256": binding["prompt_sha256"],
                    "input_signature": binding["input_signature"],
                }
                row["correct"] = (
                    row["prediction"] == truth_action if row["gt_valid"] else pd.NA
                )
                requests.append(row)
    frame = pd.DataFrame(requests)
    for _, group in frame.groupby(["sample_key", "model"], sort=False):
        signatures = {
            signature for signature in group["input_signature"] if signature is not None
        }
        if len(signatures) > 1:
            frame.loc[group.index, "output_status"] = "incompatible"
            frame.loc[group.index, "prediction"] = None
            for index in group.index:
                frame.at[index, "output_errors"] += (
                    "Frozen inputs differ across repetitions",
                )
                frame.at[index, "correct"] = (
                    False if frame.at[index, "gt_valid"] else pd.NA
                )
    frame["correct"] = frame["correct"].astype("boolean")
    if frame.groupby("model")["model_id"].nunique().gt(1).any():
        raise ValueError(
            "One model configuration refers to different saved model identities"
        )
    if frame.duplicated(["sample_key", "model", "repeat_index"]).any():
        raise ValueError("Duplicate expected requests")
    return {
        "requests": frame,
        "experiments": experiments,
        "startups": pd.DataFrame(startup_rows.values()),
        "integrity": pd.DataFrame(
            [{"path": path, "sha256": digest} for path, digest in files.hashes.items()]
        ),
    }


def class_metrics(requests: pd.DataFrame, actions: list[str]) -> pd.DataFrame:
    """Return classwise counts and metrics; GT-unsupported recall/F1 stay unknown.

    Args: requests retains all expected requests and gt_valid/correct provenance;
        actions is the complete ordered contract vocabulary, including null classes.
    Returns: model, action, support, tp/fp/fn, precision, recall and F1. Invalid or
        missing outputs produce false negatives but never fabricated class predictions.
    """
    rows = []
    for model, group in requests.groupby("model", sort=False):
        group = group.loc[group["gt_valid"]]
        prediction = group["prediction"].where(group["output_status"].eq("valid"))
        for action in actions:
            truth = group["truth_action"].eq(action)
            predicted = prediction.eq(action).fillna(False)
            tp, fp, fn = (
                int((truth & predicted).sum()),
                int((~truth & predicted).sum()),
                int((truth & ~predicted).sum()),
            )
            support = int(truth.sum())
            rows.append(
                {
                    "model": model,
                    "action": action,
                    "support": support,
                    "tp": tp,
                    "fp": fp,
                    "fn": fn,
                    "precision": tp / (tp + fp) if tp + fp else np.nan,
                    "recall": tp / support if support else np.nan,
                    "f1": 2 * tp / (2 * tp + fp + fn) if support else np.nan,
                }
            )
    return pd.DataFrame(
        rows,
        columns=[
            "model",
            "action",
            "support",
            "tp",
            "fp",
            "fn",
            "precision",
            "recall",
            "f1",
        ],
    )


def classification_metrics(requests: pd.DataFrame, actions: list[str]) -> pd.DataFrame:
    """Summarize all expected GT-valid requests, with a separate timing denominator.

    Accuracy counts unusable outputs wrong. valid_accuracy conditions on valid
    outputs. Balanced accuracy and macro F1 average only GT-supported classes.
    Timing uses every recorded finite nonnegative elapsed_s, including invalid/error
    attempts; it never conditions latency on a correctly formatted answer.
    """
    classes = class_metrics(requests, actions)
    rows = []
    for model, all_rows in requests.groupby("model", sort=False):
        group = all_rows.loc[all_rows["gt_valid"]]
        usable = group["output_status"].eq("valid")
        correct = usable & group["prediction"].eq(group["truth_action"])
        timing = pd.to_numeric(all_rows["elapsed_s"], errors="coerce")
        timing = timing.loc[np.isfinite(timing) & timing.ge(0)]
        supported = classes.loc[classes["model"].eq(model) & classes["support"].gt(0)]
        rows.append(
            {
                "model": model,
                "support": len(group),
                "n_valid": int(usable.sum()),
                "accuracy": float(correct.mean()) if len(group) else np.nan,
                "valid_accuracy": (
                    float(correct.loc[usable].mean()) if usable.any() else np.nan
                ),
                "coverage": float(usable.mean()) if len(group) else np.nan,
                "balanced_accuracy": supported["recall"].mean(),
                "macro_f1": supported["f1"].mean(),
                "n_timed": len(timing),
                "mean_s": timing.mean(),
                "median_s": timing.median(),
                "p95_s": timing.quantile(0.95) if len(timing) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def summarize_repeats(requests: pd.DataFrame) -> pd.DataFrame:
    """Describe repeated outputs without choosing a prediction using ground truth.

    A vote needs strictly more than half of expected repeats, not just a plurality
    among surviving valid answers. Missing/invalid repeats lower agreement and
    prevent unanimity. mean_correct remains unknown when current GT is unscorable.
    """
    rows = []
    grouping = [key for key in ("experiment_id", "variant_id") if key in requests] + [
        "sample_key",
        "model",
    ]
    for _, group in requests.groupby(grouping, sort=False):
        first = group.sort_values("repeat_index").iloc[0].to_dict()
        expected_values = set(group["repeat_count_expected"])
        if len(expected_values) != 1:
            raise ValueError("Inconsistent repeat denominator for one sample/model")
        expected = int(next(iter(expected_values)))
        if (
            expected < 1
            or group["repeat_index"].duplicated().any()
            or len(group) > expected
            or not group["repeat_index"]
            .map(
                lambda value: isinstance(value, (int, np.integer))
                and not isinstance(value, (bool, np.bool_))
                and 1 <= value <= expected
            )
            .all()
        ):
            raise ValueError("Invalid repeated request identity or expected count")
        valid = group.loc[
            group["output_status"].eq("valid") & group["prediction"].notna()
        ]
        counts = Counter(valid["prediction"])
        top = max(counts.values(), default=0)
        winners = [action for action, count in counts.items() if count == top]
        vote = winners[0] if len(winners) == 1 and top > expected / 2 else "NO_MAJORITY"
        timing = pd.to_numeric(group["elapsed_s"], errors="coerce")
        timing = timing.loc[np.isfinite(timing) & timing.ge(0)]
        rows.append(
            {
                **first,
                "n_expected": expected,
                "n_valid": len(valid),
                "n_unique": len(counts),
                "vote_prediction": vote,
                "agreement_fraction": top / expected,
                "unanimous": len(valid) == expected and len(counts) == 1,
                "mean_correct": (
                    group["correct"].fillna(False).sum() / expected
                    if first["gt_valid"]
                    else np.nan
                ),
                "median_elapsed_s": timing.median(),
            }
        )
    return pd.DataFrame(rows)
