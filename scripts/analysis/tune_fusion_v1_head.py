"""Tune target-cold and temporal Fusion V1 heads on cached embeddings.

The script deliberately leaves test rows untouched during model selection. It
uses protein-disjoint validation for target-cold and chronological validation
for temporal. The final head is refit on 100% of the split's training rows,
calibrated on calib, and evaluated on test once.

Every screened/confirmed/final head is saved under
``outputs/fusion_v1_tuning/runs/`` with its scaler, result JSON, and prediction
arrays. Pass ``--resume`` to reuse completed per-run outputs after an interrupt.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m scripts.analysis.tune_fusion_v1_head
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from src import config
from src.model import fusion_v1 as fv
from src.model import train_fusion_v1_reproduction as tfv
from src.model.class_conditional_conformal import (
    coverage_by_class,
    mondrian_conformal_prediction_sets,
)
from src.model.evaluate_dti_baseline import split_conformal_prediction_sets

FULL_EMBEDDING_DIR = config.ROOT / "outputs" / "fusion_v1_full"
FULL_ARTIFACT_DIR = config.ROOT / "models" / "fusion_v1_full"
DEFAULT_OUTPUT_DIR = config.ROOT / "outputs" / "fusion_v1_tuning"
DEFAULT_REPORT_JSON = config.REPORTS / "analysis" / "fusion_v1_tuning.json"
DEFAULT_REPORT_MD = config.REPORTS / "analysis" / "fusion_v1_tuning.md"
TUNED_SPLITS = ("targetcold", "temporal")
BASELINE_SPLITS = ("random", "drugcold")
SEED = 42
CONFIRM_SEEDS = (1, 2)
ALPHA = tfv.ALPHA

CONFIGS = (
    {"hidden_dim": 128, "dropout": 0.1, "lr": 1e-3, "weight_decay": 1e-4},
    {"hidden_dim": 128, "dropout": 0.2, "lr": 1e-3, "weight_decay": 1e-4},
    {"hidden_dim": 256, "dropout": 0.2, "lr": 1e-3, "weight_decay": 1e-4},
    {"hidden_dim": 256, "dropout": 0.3, "lr": 5e-4, "weight_decay": 1e-3},
    {"hidden_dim": 512, "dropout": 0.2, "lr": 1e-3, "weight_decay": 1e-4},
    {"hidden_dim": 512, "dropout": 0.3, "lr": 5e-4, "weight_decay": 1e-3},
    {"hidden_dim": 128, "dropout": 0.3, "lr": 5e-4, "weight_decay": 1e-3},
    {"hidden_dim": 256, "dropout": 0.1, "lr": 5e-4, "weight_decay": 1e-4},
)
TEMPORAL_POLICIES = ("full", "recent_2y", "recent_1y")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _jsonable(value):
    return tfv._jsonable(value)


def _config_key(config_value: dict) -> str:
    return (
        f"h{config_value['hidden_dim']}_d{config_value['dropout']}_"
        f"lr{config_value['lr']}_wd{config_value['weight_decay']}"
    )


def _run_dir(
    output_dir: Path, stage: str, split: str, config_key: str, seed: int
) -> Path:
    return output_dir / "runs" / stage / split / f"{stage}_{config_key}_seed{seed}"


def _run_key(row: dict) -> tuple[str, str, str, int]:
    return (
        str(row.get("stage", "screen")),
        str(row["split"]),
        str(row["config_key"]),
        int(row["seed"]),
    )


def _run_outputs_complete(run_dir: Path) -> bool:
    return all(
        (run_dir / name).exists()
        for name in ("fusion_head.pt", "scaler.joblib", "result.json", "predictions.npz")
    )


def load_resume_runs(report_path: Path, output_dir: Path) -> list[dict]:
    if not report_path.exists():
        return []
    try:
        raw = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    runs = []
    for row in raw:
        stage = str(row.get("stage", "screen"))
        run_dir = Path(row.get("run_dir") or _run_dir(
            output_dir, stage, row["split"], row["config_key"], int(row["seed"])
        ))
        if _run_outputs_complete(run_dir):
            row["run_dir"] = str(run_dir)
            runs.append(row)
        else:
            print(f"[resume] incomplete, will retrain: {run_dir}")
    return runs


def _upsert_run(runs: list[dict], result: dict) -> None:
    key = _run_key(result)
    for idx, row in enumerate(runs):
        if _run_key(row) == key:
            runs[idx] = result
            return
    runs.append(result)


def _write_npz(path: Path, arrays: dict) -> None:
    clean = {}
    for key, value in arrays.items():
        if value is None:
            continue
        clean[str(key)] = np.asarray(value)
    if clean:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, **clean)


def save_run_outputs(
    *,
    run_dir: Path,
    split: str,
    stage: str,
    seed: int,
    config_value: dict,
    model,
    scaler,
    result: dict,
    predictions: dict | None = None,
    model_id: str | None = None,
) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    torch = fv._require_torch()
    torch.save(
        {
            "state_dict": model.state_dict(),
            "input_dim": fv.INPUT_DIM,
            "hidden_dim": int(config_value["hidden_dim"]),
            "dropout": float(config_value["dropout"]),
            "split": split,
            "stage": stage,
            "seed": int(seed),
            "config": dict(config_value),
            "model_id": model_id or "tuning-run",
            "validation": result.get("validation"),
        },
        run_dir / "fusion_head.pt",
    )
    joblib.dump(scaler, run_dir / "scaler.joblib")
    (run_dir / "result.json").write_text(
        json.dumps(_jsonable(result), indent=2), encoding="utf-8"
    )
    _write_npz(run_dir / "predictions.npz", predictions or {})


def _mean(values) -> float:
    return float(np.mean(np.asarray(values, dtype=np.float64)))


def _std(values) -> float:
    arr = np.asarray(values, dtype=np.float64)
    return float(np.std(arr, ddof=1)) if arr.size > 1 else 0.0


def load_tuning_data(embedding_dir: Path):
    """Load cached pairs + embeddings and attach grouping metadata."""
    pairs = pd.read_parquet(embedding_dir / "sampled_pairs.parquet")
    pairs = tfv.attach_pair_metadata(pairs)
    if "label_int" not in pairs.columns:
        pairs["label_int"] = pairs["label"].map(tfv.LABEL_TO_INT).astype(np.int8)
    compound_index, compound_vectors = tfv._load_npz_arrays(
        embedding_dir / "compound_embeddings.npz"
    )
    protein_index, protein_vectors = tfv._load_npz_arrays(
        embedding_dir / "protein_embeddings.npz"
    )
    return pairs, compound_index, compound_vectors, protein_index, protein_vectors


def split_data(pairs: pd.DataFrame, split: str):
    frame = pairs.loc[pairs["split"].eq(split)].reset_index(drop=True)
    if frame.empty:
        raise RuntimeError(f"No rows for split {split}.")
    train_df = frame.loc[frame["partition"].eq("train")].reset_index(drop=True)
    calib_df = frame.loc[frame["partition"].eq("calib")].reset_index(drop=True)
    test_df = frame.loc[frame["partition"].eq("test")].reset_index(drop=True)
    return train_df, calib_df, test_df


def _validation_split(
    split: str,
    train_df: pd.DataFrame,
    labels: np.ndarray,
    seed: int,
    temporal_val_year: int | None,
):
    return tfv.make_validation_split(
        split,
        train_df,
        labels,
        seed,
        strategy="auto",
        temporal_val_year=temporal_val_year,
    )


def train_one(
    *,
    split: str,
    train_df: pd.DataFrame,
    train_c: np.ndarray,
    train_p: np.ndarray,
    train_labels: np.ndarray,
    compound_tensor,
    protein_tensor,
    compound_vectors: np.ndarray,
    protein_vectors: np.ndarray,
    device,
    config_value: dict,
    seed: int,
    temporal_val_year: int | None,
    refit_full_train: bool = False,
    verbose: bool = False,
):
    train_pos, val_pos, validation_metadata = _validation_split(
        split, train_df, train_labels, seed, temporal_val_year
    )
    val_scaler = tfv._fit_scaler_indexed(
        train_c[train_pos], train_p[train_pos], compound_vectors, protein_vectors
    )
    full_scaler = (
        tfv._fit_scaler_indexed(train_c, train_p, compound_vectors, protein_vectors)
        if refit_full_train
        else val_scaler
    )
    model, training = tfv.train_head_indexed_validated(
        train_c,
        train_p,
        train_labels,
        compound_tensor,
        protein_tensor,
        val_scaler,
        seed,
        device,
        train_pos=train_pos,
        val_pos=val_pos,
        validation_metadata=validation_metadata,
        hidden_dim=int(config_value["hidden_dim"]),
        dropout=float(config_value["dropout"]),
        lr=float(config_value["lr"]),
        weight_decay=float(config_value["weight_decay"]),
        epochs=tfv.EPOCHS,
        patience=tfv.PATIENCE,
        batch_size=tfv.BATCH_SIZE,
        refit_full_train=refit_full_train,
        refit_scaler=full_scaler,
        verbose=verbose,
    )
    mean_t, scale_t = tfv._scaler_tensors(val_scaler, device)
    val_logits = tfv._predict_logits_indexed(
        model,
        train_c[val_pos],
        train_p[val_pos],
        compound_tensor,
        protein_tensor,
        mean_t,
        scale_t,
        device,
    )
    val_probs = tfv._probabilities(val_logits, 1.0)
    val_metrics = tfv.classification_metrics(train_labels[val_pos], val_probs)
    result = {
        "split": split,
        "seed": int(seed),
        "temporal_val_year": (
            int(temporal_val_year) if temporal_val_year is not None else None
        ),
        "config": dict(config_value),
        "config_key": _config_key(config_value),
        "validation": validation_metadata,
        "val_metrics": val_metrics,
        "training": {
            key: value for key, value in training.items() if key != "history"
        },
        "history": training.get("history", []),
        "refit_full_train": bool(refit_full_train),
    }
    predictions = {
        "row_positions": val_pos,
        "logits": val_logits,
        "probabilities": val_probs,
        "labels": train_labels[val_pos],
        "pik": train_df.iloc[val_pos]["pik"].to_numpy(),
        "accession": train_df.iloc[val_pos]["accession"].to_numpy(),
    }
    return model, val_scaler, full_scaler, training, result, predictions


def _select_top_configs(results: list[dict], split: str, count: int) -> list[dict]:
    grouped: dict[str, list[dict]] = {}
    for row in results:
        if row["split"] == split:
            grouped.setdefault(row["config_key"], []).append(row)
    ranked = []
    for key, rows in grouped.items():
        ranked.append(
            {
                "config_key": key,
                "config": rows[0]["config"],
                "mean_val_auc": _mean([r["val_metrics"]["roc_auc"] for r in rows]),
                "sd_val_auc": _std([r["val_metrics"]["roc_auc"] for r in rows]),
                "mean_val_log_loss": _mean([r["val_metrics"]["log_loss"] for r in rows]),
                "mean_val_balanced_accuracy": _mean(
                    [r["val_metrics"]["balanced_accuracy"] for r in rows]
                ),
                "runs": len(rows),
            }
        )
    ranked.sort(key=lambda row: (-row["mean_val_auc"], row["mean_val_log_loss"]))
    return ranked[:count]


def _temporal_final_indices(
    years: np.ndarray, labels: np.ndarray, policy: str, seed: int
) -> tuple[np.ndarray, np.ndarray]:
    n = len(years)
    max_year = int(np.nanmax(years))
    if policy == "full":
        return train_test_split(
            np.arange(n),
            test_size=0.5,
            random_state=seed,
            stratify=labels,
        )
    if policy == "recent_2y":
        fit = np.flatnonzero(years <= max_year - 2)
        conformal = np.flatnonzero(years >= max_year - 1)
    elif policy == "recent_1y":
        fit = np.flatnonzero(years == max_year - 1)
        conformal = np.flatnonzero(years == max_year)
    else:
        raise ValueError(f"Unknown temporal calibration policy: {policy}")
    for name, idx in (("fit", fit), ("conformal", conformal)):
        if len(idx) == 0 or len(np.unique(labels[idx])) < 2:
            raise ValueError(f"Temporal {policy} {name} partition is invalid.")
    return fit, conformal


def _temporal_internal_indices(
    years: np.ndarray, labels: np.ndarray, policy: str, seed: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    eval_year = int(np.nanmax(years))
    eval_idx = np.flatnonzero(years == eval_year)
    remaining = np.flatnonzero(years < eval_year)
    if policy == "full":
        fit, conformal = train_test_split(
            remaining,
            test_size=0.5,
            random_state=seed,
            stratify=labels[remaining],
        )
    elif policy == "recent_2y":
        conformal = remaining[years[remaining] >= eval_year - 2]
        fit = remaining[years[remaining] < eval_year - 2]
    elif policy == "recent_1y":
        conformal = remaining[years[remaining] == eval_year - 1]
        fit = remaining[years[remaining] == eval_year - 2]
    else:
        raise ValueError(f"Unknown temporal calibration policy: {policy}")
    for name, idx in (("fit", fit), ("conformal", conformal), ("eval", eval_idx)):
        if len(idx) == 0 or len(np.unique(labels[idx])) < 2:
            raise ValueError(f"Temporal internal {policy} {name} partition is invalid.")
    return fit, conformal, eval_idx


def evaluate_temporal_calibration(
    *,
    logits: np.ndarray,
    labels: np.ndarray,
    calib_years: np.ndarray,
    test_logits: np.ndarray,
    test_labels: np.ndarray,
    seed: int,
) -> dict:
    """Compare pre-registered calibration policies using calib-only validation."""
    internal = {}
    for policy in TEMPORAL_POLICIES:
        fit_idx, conformal_idx, eval_idx = _temporal_internal_indices(
            calib_years, labels, policy, seed
        )
        temperature = tfv.fit_temperature(logits[fit_idx], labels[fit_idx])
        conformal_probs = tfv._probabilities(logits[conformal_idx], temperature)
        eval_probs = tfv._probabilities(logits[eval_idx], temperature)
        marginal_included, marginal_q = split_conformal_prediction_sets(
            conformal_probs, labels[conformal_idx], eval_probs, alpha=ALPHA
        )
        mondrian_included, mondrian_q = mondrian_conformal_prediction_sets(
            conformal_probs, labels[conformal_idx], eval_probs, alpha=ALPHA
        )
        marginal = coverage_by_class(marginal_included, labels[eval_idx])
        mondrian = coverage_by_class(mondrian_included, labels[eval_idx])
        coverage = float(mondrian["empirical_coverage_percent"])
        set_size = float(mondrian["mean_prediction_set_size"])
        score = abs(coverage - 100.0 * (1.0 - ALPHA)) + 5.0 * max(0.0, set_size - 1.0)
        internal[policy] = {
            "fit_rows": int(len(fit_idx)),
            "conformal_rows": int(len(conformal_idx)),
            "eval_rows": int(len(eval_idx)),
            "temperature": float(temperature),
            "marginal_quantile": float(marginal_q),
            "mondrian_quantiles": [float(mondrian_q[0]), float(mondrian_q[1])],
            "marginal": marginal,
            "mondrian": mondrian,
            "selection_score": float(score),
        }

    selected = min(
        TEMPORAL_POLICIES,
        key=lambda policy: (
            internal[policy]["selection_score"],
            TEMPORAL_POLICIES.index(policy),
        ),
    )

    test_policies = {}
    for policy in TEMPORAL_POLICIES:
        fit_idx, conformal_idx = _temporal_final_indices(
            calib_years, labels, policy, seed
        )
        temperature = tfv.fit_temperature(logits[fit_idx], labels[fit_idx])
        conformal_probs = tfv._probabilities(logits[conformal_idx], temperature)
        policy_test_probs = tfv._probabilities(test_logits, temperature)
        marginal_included, marginal_q = split_conformal_prediction_sets(
            conformal_probs, labels[conformal_idx], policy_test_probs, alpha=ALPHA
        )
        mondrian_included, mondrian_q = mondrian_conformal_prediction_sets(
            conformal_probs, labels[conformal_idx], policy_test_probs, alpha=ALPHA
        )
        test_policies[policy] = {
            "fit_rows": int(len(fit_idx)),
            "conformal_rows": int(len(conformal_idx)),
            "temperature": float(temperature),
            "marginal_quantile": float(marginal_q),
            "mondrian_quantiles": [float(mondrian_q[0]), float(mondrian_q[1])],
            "marginal": coverage_by_class(marginal_included, test_labels),
            "mondrian": coverage_by_class(mondrian_included, test_labels),
        }

    return {
        "alpha": ALPHA,
        "internal_validation_year": int(np.nanmax(calib_years)),
        "internal": internal,
        "selected_policy": selected,
        "test_policies_exploratory": test_policies,
    }


def final_train(
    *,
    split: str,
    train_df: pd.DataFrame,
    calib_df: pd.DataFrame,
    test_df: pd.DataFrame,
    train_c: np.ndarray,
    train_p: np.ndarray,
    train_labels: np.ndarray,
    calib_c: np.ndarray,
    calib_p: np.ndarray,
    calib_labels: np.ndarray,
    test_c: np.ndarray,
    test_p: np.ndarray,
    test_labels: np.ndarray,
    compound_tensor,
    protein_tensor,
    compound_vectors: np.ndarray,
    protein_vectors: np.ndarray,
    device,
    config_value: dict,
    seed: int,
    temporal_val_year: int | None,
):
    train_pos, val_pos, validation_metadata = _validation_split(
        split, train_df, train_labels, seed, temporal_val_year
    )
    val_scaler = tfv._fit_scaler_indexed(
        train_c[train_pos], train_p[train_pos], compound_vectors, protein_vectors
    )
    full_scaler = tfv._fit_scaler_indexed(
        train_c, train_p, compound_vectors, protein_vectors
    )
    model, training = tfv.train_head_indexed_validated(
        train_c,
        train_p,
        train_labels,
        compound_tensor,
        protein_tensor,
        val_scaler,
        seed,
        device,
        train_pos=train_pos,
        val_pos=val_pos,
        validation_metadata=validation_metadata,
        hidden_dim=int(config_value["hidden_dim"]),
        dropout=float(config_value["dropout"]),
        lr=float(config_value["lr"]),
        weight_decay=float(config_value["weight_decay"]),
        epochs=tfv.EPOCHS,
        patience=tfv.PATIENCE,
        batch_size=tfv.BATCH_SIZE,
        refit_full_train=True,
        refit_scaler=full_scaler,
        verbose=False,
    )
    mean_t, scale_t = tfv._scaler_tensors(full_scaler, device)
    calib_logits = tfv._predict_logits_indexed(
        model,
        calib_c,
        calib_p,
        compound_tensor,
        protein_tensor,
        mean_t,
        scale_t,
        device,
    )
    test_logits = tfv._predict_logits_indexed(
        model,
        test_c,
        test_p,
        compound_tensor,
        protein_tensor,
        mean_t,
        scale_t,
        device,
    )

    temporal_calibration = None
    if split == "temporal":
        temporal_calibration = evaluate_temporal_calibration(
            logits=calib_logits,
            labels=calib_labels,
            calib_years=pd.to_numeric(calib_df["year"], errors="coerce").to_numpy(),
            test_logits=test_logits,
            test_labels=test_labels,
            seed=seed,
        )
        selected_policy = temporal_calibration["selected_policy"]
        fit_idx, conformal_idx = _temporal_final_indices(
            pd.to_numeric(calib_df["year"], errors="coerce").to_numpy(),
            calib_labels,
            selected_policy,
            seed,
        )
    else:
        selected_policy = "full_random"
        fit_idx, conformal_idx = train_test_split(
            np.arange(len(calib_labels)),
            test_size=0.5,
            random_state=seed,
            stratify=calib_labels,
        )

    temperature = tfv.fit_temperature(calib_logits[fit_idx], calib_labels[fit_idx])
    conformal_probs = tfv._probabilities(calib_logits[conformal_idx], temperature)
    conformal_labels = calib_labels[conformal_idx]
    test_probs = tfv._probabilities(test_logits, temperature)
    marginal_included, marginal_q = split_conformal_prediction_sets(
        conformal_probs, conformal_labels, test_probs, alpha=ALPHA
    )
    mondrian_included, mondrian_q = mondrian_conformal_prediction_sets(
        conformal_probs, conformal_labels, test_probs, alpha=ALPHA
    )
    marginal = coverage_by_class(marginal_included, test_labels)
    mondrian = coverage_by_class(mondrian_included, test_labels)
    metrics = tfv.classification_metrics(test_labels, test_probs)
    calibration = {
        "alpha": ALPHA,
        "temperature": float(temperature),
        "fit_rows": int(len(fit_idx)),
        "conformal_rows": int(len(conformal_idx)),
        "calibration_policy": selected_policy,
        "marginal": {"quantile": float(marginal_q), **marginal},
        "mondrian": {
            "quantiles": [float(mondrian_q[0]), float(mondrian_q[1])],
            **mondrian,
        },
    }
    predictions = {
        "train_positions": train_pos,
        "validation_positions": val_pos,
        "fit_indices": fit_idx,
        "conformal_indices": conformal_idx,
        "calib_c": calib_c,
        "calib_p": calib_p,
        "calib_labels": calib_labels,
        "calib_logits": calib_logits,
        "test_c": test_c,
        "test_p": test_p,
        "test_labels": test_labels,
        "test_logits": test_logits,
        "test_probs": test_probs,
    }
    for prefix, frame in (("calib", calib_df), ("test", test_df)):
        for column in ("pik", "accession", "year"):
            if column in frame.columns:
                predictions[f"{prefix}_{column}"] = frame[column].to_numpy()
    return {
        "model": model,
        "scaler": full_scaler,
        "training": training,
        "calibration": calibration,
        "test_metrics": metrics,
        "temporal_calibration": temporal_calibration,
        "sample_counts": {
            "train": int(len(train_df)),
            "calib": int(len(calib_df)),
            "test": int(len(test_df)),
        },
        "validation": validation_metadata,
        "predictions": predictions,
    }


def copy_baseline_split(split: str, artifact_dir: Path) -> None:
    paths = fv.artifact_paths(split, FULL_ARTIFACT_DIR)
    targets = fv.artifact_paths(split, artifact_dir)
    for key in ("head", "scaler", "calibration", "metrics"):
        shutil.copy2(paths[key], targets[key])


def write_artifact(
    *,
    artifact_dir: Path,
    model_id: str,
    final_results: dict,
    selection: dict,
    report: dict,
) -> dict:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    for split in BASELINE_SPLITS:
        copy_baseline_split(split, artifact_dir)

    baseline_manifest = fv.load_manifest(FULL_ARTIFACT_DIR) or {}
    split_summary = {}
    split_provenance = {}
    for split in BASELINE_SPLITS:
        baseline = fv.load_metrics(split, FULL_ARTIFACT_DIR)
        split_summary[split] = baseline_manifest.get("splits", {}).get(split, {})
        split_provenance[split] = {
            "source": "baseline",
            "model_id": baseline_manifest.get("model_id"),
        }

    for split, result in final_results.items():
        paths = fv.artifact_paths(split, artifact_dir)
        config_value = selection[split]["config"]
        calibration = result["calibration"]
        metrics = result["test_metrics"]
        torch = fv._require_torch()
        torch.save(
            {
                "state_dict": result["model"].state_dict(),
                "input_dim": fv.INPUT_DIM,
                "hidden_dim": int(config_value["hidden_dim"]),
                "dropout": float(config_value["dropout"]),
                "split": split,
                "model_id": model_id,
                "temperature": float(calibration["temperature"]),
                "validation": result["validation"],
                "refit_full_train": True,
                "best_epoch": int(result["training"]["pre_refit_best_epoch"]),
            },
            paths["head"],
        )
        joblib.dump(result["scaler"], paths["scaler"])
        _write_npz(
            artifact_dir / f"predictions_{split}.npz",
            result.get("predictions", {}),
        )
        paths["calibration"].write_text(
            json.dumps(_jsonable(calibration), indent=2), encoding="utf-8"
        )
        baseline = fv.load_metrics(split, FULL_ARTIFACT_DIR)
        split_metrics = {
            "split": split,
            "model_id": model_id,
            "training": {
                key: value
                for key, value in result["training"].items()
                if key != "history"
            },
            "sample_counts": result["sample_counts"],
            "test_metrics": metrics,
            "conformal": {
                "marginal": calibration["marginal"],
                "mondrian": calibration["mondrian"],
            },
            "calibration_policy": calibration["calibration_policy"],
            "baseline_test_metrics": baseline.get("test_metrics"),
            "baseline_conformal": baseline.get("conformal"),
            "temporal_calibration": result["temporal_calibration"],
        }
        paths["metrics"].write_text(
            json.dumps(_jsonable(split_metrics), indent=2), encoding="utf-8"
        )
        mondrian = calibration["mondrian"]
        split_summary[split] = {
            "sample_counts": result["sample_counts"],
            "accuracy": metrics["accuracy"],
            "roc_auc": metrics["roc_auc"],
            "average_precision": metrics["average_precision"],
            "balanced_accuracy": metrics["balanced_accuracy"],
            "brier_score": metrics["brier_score"],
            "temperature": calibration["temperature"],
            "marginal_coverage_percent": calibration["marginal"][
                "empirical_coverage_percent"
            ],
            "mondrian_coverage_percent": mondrian["empirical_coverage_percent"],
            "mondrian_inactive_coverage_percent": mondrian[
                "inactive_coverage_percent"
            ],
            "mondrian_active_coverage_percent": mondrian["active_coverage_percent"],
            "mean_prediction_set_size": mondrian["mean_prediction_set_size"],
            "empty_set_count": mondrian["empty_set_count"],
            "validation_strategy": result["validation"]["strategy"],
            "refit_full_train": True,
            "calibration_policy": calibration["calibration_policy"],
        }
        split_provenance[split] = {
            "source": "tuned",
            "config": config_value,
            "validation": result["validation"],
        }

    manifest = {
        "artifact_version": fv.ARTIFACT_VERSION,
        "model_id": model_id,
        "created_utc": _utc_now(),
        "not_the_original_week12_checkpoint": True,
        "description": (
            "Locally tuned Fusion V1 model: random and drug-cold heads are copied "
            "from the baseline full model; target-cold uses protein-disjoint "
            "validation and temporal uses chronological validation. Test was not "
            "used for selection."
        ),
        "encoders": {
            "compound": fv.CHEMBERTA_NAME,
            "compound_dim": fv.COMPOUND_DIM,
            "protein": fv.ESM2_NAME,
            "protein_dim": fv.PROTEIN_DIM,
        },
        "pooling": (
            "Mean last hidden states excluding padding/special tokens; proteins "
            "use residue-weighted aggregation over 1022-aa chunks."
        ),
        "input_dim": fv.INPUT_DIM,
        "hidden_dim": "per_split",
        "dropout": "per_split",
        "alpha": ALPHA,
        "seed": SEED,
        "sample_caps": baseline_manifest.get("sample_caps"),
        "splits": split_summary,
        "split_provenance": split_provenance,
        "tuning": {
            "selection": selection,
            "search_configs": list(CONFIGS),
            "confirm_seeds": list(CONFIRM_SEEDS),
            "temporal_calibration": final_results.get("temporal", {}).get(
                "temporal_calibration"
            )
            if isinstance(final_results, dict)
            else None,
        },
    }
    (artifact_dir / "manifest.json").write_text(
        json.dumps(_jsonable(manifest), indent=2), encoding="utf-8"
    )
    return manifest


def render_markdown(report: dict) -> str:
    lines = [
        "# Fusion V1 Target-Cold and Temporal Tuning",
        "",
        f"Generated UTC: `{report['generated_utc']}`",
        "",
        "> [!NOTE]",
        "> Test partitions were not used for configuration or checkpoint selection.",
        "> `targetcold` uses protein-disjoint validation; `temporal` uses chronological",
        "> validation. Final heads are refit on 100% of each split's train partition.",
        "",
        "## Final comparison",
        "",
        "| Split | Baseline ROC-AUC | Tuned ROC-AUC | Baseline accuracy | Tuned accuracy | Baseline coverage | Tuned coverage |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for split, row in report["final"].items():
        base = row["baseline_test_metrics"]
        tuned = row["test_metrics"]
        base_cov = row["baseline_conformal"]["mondrian"]["empirical_coverage_percent"]
        tuned_cov = row["conformal"]["mondrian"]["empirical_coverage_percent"]
        lines.append(
            f"| `{split}` | {base['roc_auc']:.4f} | {tuned['roc_auc']:.4f} | "
            f"{100.0 * base['accuracy']:.2f}% | {100.0 * tuned['accuracy']:.2f}% | "
            f"{base_cov:.2f}% | {tuned_cov:.2f}% |"
        )
    lines.extend(
        [
            "",
            "## Selected configurations",
            "",
            "| Split | Hidden | Dropout | LR | Weight decay | Validation |",
            "|---|---:|---:|---:|---:|---|",
        ]
    )
    for split, row in report["selection"].items():
        cfg = row["config"]
        lines.append(
            f"| `{split}` | {cfg['hidden_dim']} | {cfg['dropout']} | "
            f"{cfg['lr']} | {cfg['weight_decay']} | {row['validation_strategy']} |"
        )
    lines.extend(
        [
            "",
            "## Validation results",
            "",
            "| Split | Seed | Validation | ROC-AUC | Log loss | Balanced accuracy |",
            "|---|---:|---|---:|---:|---:|",
        ]
    )
    for row in report["runs"]:
        val = row["val_metrics"]
        lines.append(
            f"| `{row['split']}` | {row['seed']} | "
            f"{row['validation']['strategy']} | {val['roc_auc']:.4f} | "
            f"{val['log_loss']:.4f} | {val['balanced_accuracy']:.4f} |"
        )
    temporal = report.get("temporal_calibration")
    if temporal:
        lines.extend(
            [
                "",
                "## Temporal calibration policy",
                "",
                f"Selected policy: `{temporal['selected_policy']}` "
                f"(internal validation year `{temporal['internal_validation_year']}`).",
                "",
                "| Policy | Internal coverage | Internal set size | Test coverage (exploratory) | Test set size |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for policy in TEMPORAL_POLICIES:
            internal = temporal["internal"][policy]["mondrian"]
            test = temporal["test_policies_exploratory"][policy]["mondrian"]
            lines.append(
                f"| `{policy}` | {internal['empirical_coverage_percent']:.2f}% | "
                f"{internal['mean_prediction_set_size']:.3f} | "
                f"{test['empirical_coverage_percent']:.2f}% | "
                f"{test['mean_prediction_set_size']:.3f} |"
            )
    lines.extend(
        [
            "",
            "## Artifact",
            "",
            f"- Directory: `{report['artifact_dir']}`",
            f"- Model ID: `{report['model_id']}`",
            "- `random` and `drugcold` are copied from the baseline model and unchanged.",
            "- `targetcold` and `temporal` are refit on 100% of their train partitions.",
            "- Per-run checkpoints, scalers, JSON, and prediction arrays are under "
            f"`{Path(report['output_dir']) / 'runs'}`.",
            "- Final test/calibration prediction arrays are also copied into the artifact.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--embedding-dir", type=Path, default=FULL_EMBEDDING_DIR
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--artifact-dir", type=Path, default=None
    )
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument(
        "--top-configs", type=int, default=3, help="Configs to confirm per split."
    )
    parser.add_argument(
        "--screen-configs",
        type=int,
        default=len(CONFIGS),
        help="Number of configs to screen.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Reuse completed per-run outputs from tuning_runs.json.",
    )
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    torch = fv._require_torch()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")
    print(f"Loading cached data from {args.embedding_dir}")
    pairs, compound_index, compound_vectors, protein_index, protein_vectors = (
        load_tuning_data(args.embedding_dir)
    )
    compound_tensor = torch.from_numpy(compound_vectors).to(device)
    protein_tensor = torch.from_numpy(protein_vectors).to(device)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.output_dir / "tuning_runs.json"
    if not args.resume and report_path.exists():
        backup = report_path.with_name(f"tuning_runs_prev_{_utc_stamp()}.json")
        shutil.copy2(report_path, backup)
        print(f"[backup] {backup}")
    runs: list[dict] = (
        load_resume_runs(report_path, args.output_dir) if args.resume else []
    )
    if runs:
        print(f"[resume] loaded {len(runs)} completed runs")
    final_results: dict[str, dict] = {}
    selection: dict[str, dict] = {}
    split_contexts: dict[str, dict] = {}

    configs = list(CONFIGS[: args.screen_configs])
    for split in TUNED_SPLITS:
        train_df, calib_df, test_df = split_data(pairs, split)
        train_c, train_p, train_labels = tfv._pairs_to_indices(
            train_df, compound_index, protein_index
        )
        calib_c, calib_p, calib_labels = tfv._pairs_to_indices(
            calib_df, compound_index, protein_index
        )
        test_c, test_p, test_labels = tfv._pairs_to_indices(
            test_df, compound_index, protein_index
        )
        split_contexts[split] = {
            "train_df": train_df,
            "calib_df": calib_df,
            "test_df": test_df,
            "train_c": train_c,
            "train_p": train_p,
            "train_labels": train_labels,
            "calib_c": calib_c,
            "calib_p": calib_p,
            "calib_labels": calib_labels,
            "test_c": test_c,
            "test_p": test_p,
            "test_labels": test_labels,
        }
        temporal_val_year = 2019 if split == "temporal" else None
        for config_value in configs:
            config_key = _config_key(config_value)
            stage = "screen"
            run_dir = _run_dir(args.output_dir, stage, split, config_key, args.seed)
            key = (stage, split, config_key, int(args.seed))
            if args.resume and any(_run_key(row) == key for row in runs):
                print(f"[resume] skip {stage} {split} {config_key} seed={args.seed}")
                continue
            print(f"[screen] {split} {config_key} seed={args.seed}")
            model, _, full_scaler, _, result, prediction = train_one(
                split=split,
                train_df=train_df,
                train_c=train_c,
                train_p=train_p,
                train_labels=train_labels,
                compound_tensor=compound_tensor,
                protein_tensor=protein_tensor,
                compound_vectors=compound_vectors,
                protein_vectors=protein_vectors,
                device=device,
                config_value=config_value,
                seed=args.seed,
                temporal_val_year=temporal_val_year,
                refit_full_train=False,
                verbose=args.verbose,
            )
            result["stage"] = stage
            result["run_dir"] = str(run_dir)
            save_run_outputs(
                run_dir=run_dir,
                split=split,
                stage=stage,
                seed=args.seed,
                config_value=config_value,
                model=model,
                scaler=full_scaler,
                result=result,
                predictions=prediction,
            )
            _upsert_run(runs, result)
            report_path.write_text(
                json.dumps(_jsonable(runs), indent=2), encoding="utf-8"
            )

    top_by_split = {
        split: _select_top_configs(runs, split, args.top_configs)
        for split in TUNED_SPLITS
    }
    for split in TUNED_SPLITS:
        configs_to_confirm = top_by_split[split]
        for candidate in configs_to_confirm:
            for seed in CONFIRM_SEEDS:
                if seed == args.seed:
                    continue
                stage = "confirm"
                config_value = candidate["config"]
                config_key = candidate["config_key"]
                run_dir = _run_dir(args.output_dir, stage, split, config_key, seed)
                key = (stage, split, config_key, int(seed))
                if args.resume and any(_run_key(row) == key for row in runs):
                    print(
                        f"[resume] skip {stage} {split} {config_key} seed={seed}"
                    )
                    continue
                train_df = split_contexts[split]["train_df"]
                print(f"[confirm] {split} {config_key} seed={seed}")
                temporal_val_year = 2019 if split == "temporal" else None
                model, _, full_scaler, _, result, prediction = train_one(
                    split=split,
                    train_df=train_df,
                    train_c=split_contexts[split]["train_c"],
                    train_p=split_contexts[split]["train_p"],
                    train_labels=split_contexts[split]["train_labels"],
                    compound_tensor=compound_tensor,
                    protein_tensor=protein_tensor,
                    compound_vectors=compound_vectors,
                    protein_vectors=protein_vectors,
                    device=device,
                    config_value=config_value,
                    seed=seed,
                    temporal_val_year=temporal_val_year,
                    refit_full_train=False,
                    verbose=args.verbose,
                )
                result["stage"] = stage
                result["run_dir"] = str(run_dir)
                save_run_outputs(
                    run_dir=run_dir,
                    split=split,
                    stage=stage,
                    seed=seed,
                    config_value=config_value,
                    model=model,
                    scaler=full_scaler,
                    result=result,
                    predictions=prediction,
                )
                _upsert_run(runs, result)
                report_path.write_text(
                    json.dumps(_jsonable(runs), indent=2), encoding="utf-8"
                )

    stamp = _utc_stamp()
    model_id = f"fusion-v1-tuned-{stamp}"
    artifact_dir = args.artifact_dir or (
        config.ROOT / "models" / f"fusion_v1_full_tuned_{stamp}"
    )
    for split in TUNED_SPLITS:
        ranked = _select_top_configs(
            [row for row in runs if row["split"] == split],
            split,
            args.top_configs,
        )
        winner = ranked[0] if ranked else {
            "config": configs[0],
            "config_key": _config_key(configs[0]),
            "mean_val_auc": float("nan"),
            "sd_val_auc": float("nan"),
            "mean_val_log_loss": float("nan"),
        }
        selection[split] = {
            **winner,
            "validation_strategy": (
                "protein_disjoint_10pct" if split == "targetcold" else "chronological_2019"
            ),
        }
        ctx = split_contexts[split]
        print(f"[final] {split} {winner['config_key']}")
        final = final_train(
            split=split,
            train_df=ctx["train_df"],
            calib_df=ctx["calib_df"],
            test_df=ctx["test_df"],
            train_c=ctx["train_c"],
            train_p=ctx["train_p"],
            train_labels=ctx["train_labels"],
            calib_c=ctx["calib_c"],
            calib_p=ctx["calib_p"],
            calib_labels=ctx["calib_labels"],
            test_c=ctx["test_c"],
            test_p=ctx["test_p"],
            test_labels=ctx["test_labels"],
            compound_tensor=compound_tensor,
            protein_tensor=protein_tensor,
            compound_vectors=compound_vectors,
            protein_vectors=protein_vectors,
            device=device,
            config_value=winner["config"],
            seed=args.seed,
            temporal_val_year=2019 if split == "temporal" else None,
        )
        final_results[split] = final
        stage = "final"
        config_key = winner["config_key"]
        run_dir = _run_dir(args.output_dir, stage, split, config_key, args.seed)
        final_doc = {
            "split": split,
            "stage": stage,
            "seed": int(args.seed),
            "config": dict(winner["config"]),
            "config_key": config_key,
            "model_id": model_id,
            "run_dir": str(run_dir),
            "validation": final["validation"],
            "training": {
                key: value
                for key, value in final["training"].items()
                if key != "history"
            },
            "history": final["training"].get("history", []),
            "calibration": final["calibration"],
            "test_metrics": final["test_metrics"],
            "temporal_calibration": final["temporal_calibration"],
            "sample_counts": final["sample_counts"],
            "refit_full_train": True,
        }
        save_run_outputs(
            run_dir=run_dir,
            split=split,
            stage=stage,
            seed=args.seed,
            config_value=winner["config"],
            model=final["model"],
            scaler=final["scaler"],
            result=final_doc,
            predictions=final["predictions"],
            model_id=model_id,
        )
    report = {
        "generated_utc": _utc_now(),
        "seed": args.seed,
        "device": str(device),
        "embedding_dir": str(args.embedding_dir),
        "output_dir": str(args.output_dir),
        "artifact_dir": str(artifact_dir),
        "model_id": model_id,
        "runs": runs,
        "top_configs": top_by_split,
        "selection": selection,
        "final": {
            split: {
                "test_metrics": result["test_metrics"],
                "conformal": result["calibration"],
                "baseline_test_metrics": fv.load_metrics(
                    split, FULL_ARTIFACT_DIR
                ).get("test_metrics"),
                "baseline_conformal": fv.load_metrics(
                    split, FULL_ARTIFACT_DIR
                ).get("conformal"),
                "training": {
                    key: value
                    for key, value in result["training"].items()
                    if key != "history"
                },
                "validation": result["validation"],
                "sample_counts": result["sample_counts"],
            }
            for split, result in final_results.items()
        },
        "temporal_calibration": final_results.get("temporal", {}).get(
            "temporal_calibration"
        ),
    }
    manifest = write_artifact(
        artifact_dir=artifact_dir,
        model_id=model_id,
        final_results=final_results,
        selection=selection,
        report=report,
    )
    report["manifest_model_id"] = manifest["model_id"]
    args.report_json.parent.mkdir(parents=True, exist_ok=True)
    args.report_json.write_text(
        json.dumps(_jsonable(report), indent=2), encoding="utf-8"
    )
    args.report_md.parent.mkdir(parents=True, exist_ok=True)
    args.report_md.write_text(render_markdown(report), encoding="utf-8")
    copies = {
        report_path: artifact_dir / "tuning_runs.json",
        args.report_json: artifact_dir / "tuning_report.json",
        args.report_md: artifact_dir / "tuning_report.md",
    }
    for source, target in copies.items():
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)
    print(f"Artifact: {artifact_dir}")
    print(f"Report: {args.report_json}")
    print(f"Report: {args.report_md}")
    print(f"Per-run outputs: {args.output_dir / 'runs'}")


if __name__ == "__main__":
    main()
