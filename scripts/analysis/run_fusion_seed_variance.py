"""Run 5-seed Fusion V1 variance experiments and write summary reports.

Experiment A runs full-dataset Fusion V1 across seeds 1..5 (model + calibration
seed spread on fixed full partitions). Experiment B runs the 5k/1k/2k row-capped
pilot across seeds 1..5 (fresh stratified row sampling + model + calibration
spread) to quantify benchmark sampling variability.

Existing reference checkpoints (models/fusion_v1_full/ and
models/fusion_v1_reproduction/) are never overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit, train_test_split

from src import config
from src.model import fusion_v1 as fv
from src.model import train_fusion_v1_reproduction as tfv
from src.model.class_conditional_conformal import (
    coverage_by_class,
    mondrian_conformal_prediction_sets,
)

SEEDS = (1, 2, 3, 4, 5)
PILOT_SEEDS = tuple(range(1, 21))
METRICS = (
    "roc_auc",
    "accuracy",
    "balanced_accuracy",
    "mondrian_coverage_percent",
)
METRIC_LABELS = {
    "roc_auc": "ROC-AUC",
    "accuracy": "Accuracy",
    "balanced_accuracy": "Balanced accuracy",
    "mondrian_coverage_percent": "Mondrian coverage (%)",
}

FULL_REF_ARTIFACT_DIR = config.ROOT / "models" / "fusion_v1_full"
FULL_EMBEDDING_DIR = config.ROOT / "outputs" / "fusion_v1_full"
FULL_SEEDS_ARTIFACT_ROOT = config.ROOT / "models" / "fusion_v1_full_seeds"
FULL_SEEDS_CACHE_ROOT = config.ROOT / "outputs" / "fusion_v1_full_seeds"
PILOT_SEEDS_ARTIFACT_ROOT = config.ROOT / "models" / "fusion_v1_pilot_seeds"
PILOT_SEEDS_CACHE_ROOT = config.ROOT / "outputs" / "fusion_v1_pilot_seeds"
LOG_PATH = FULL_SEEDS_CACHE_ROOT / "seed_variance_run.log"
DISJOINT_CHECK_PATH = FULL_SEEDS_CACHE_ROOT / "targetcold_disjoint_val_check.json"
REPORT_JSON = config.REPORTS / "analysis" / "fusion_seed_variance.json"
REPORT_MD = config.REPORTS / "analysis" / "fusion_seed_variance.md"

PILOT_RECORDED_TEMPORAL_AUC = 0.7084
PILOT_REPRO_TEMPORAL_AUC = 0.6465
FULL_REF_MODEL_ID = "fusion-v1-full-20261204T184537Z"
SHARED_CONFIG_KEYS = (
    "encoders",
    "pooling",
    "input_dim",
    "hidden_dim",
    "dropout",
    "alpha",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_manifests_consistent(
    manifests: Sequence[dict],
    expected_caps: dict[str, int | None],
    *,
    check_artifact_version: bool = True,
) -> None:
    """Assert every manifest in an experiment agrees on hyperparameters, caps, and splits."""
    if not manifests:
        raise ValueError("Expected at least one manifest.")
    seen_ids: set[str] = set()
    seen_seeds: set[int] = set()
    ref = manifests[0]
    keys = (
        ("artifact_version", *SHARED_CONFIG_KEYS)
        if check_artifact_version
        else SHARED_CONFIG_KEYS
    )
    for manifest in manifests:
        model_id = str(manifest["model_id"])
        seed = int(manifest["seed"])
        if model_id in seen_ids:
            raise AssertionError(f"Duplicate model_id: {model_id}")
        if seed in seen_seeds:
            raise AssertionError(f"Duplicate seed: {seed}")
        seen_ids.add(model_id)
        seen_seeds.add(seed)

        if manifest.get("sample_caps") != expected_caps:
            raise AssertionError(
                f"Sample caps mismatch in {model_id}: "
                f"{manifest.get('sample_caps')} != {expected_caps}"
            )
        for key in keys:
            if manifest.get(key) != ref.get(key):
                raise AssertionError(
                    f"Config mismatch for {key!r} in {model_id}: "
                    f"{manifest.get(key)} != {ref.get(key)}"
                )
        splits = manifest.get("splits") or {}
        if tuple(splits.keys()) != fv.SPLITS and set(splits.keys()) != set(fv.SPLITS):
            raise AssertionError(f"Split mismatch in {model_id}: {list(splits.keys())}")
        for split_name in fv.SPLITS:
            if splits[split_name].get("sample_counts") != ref["splits"][split_name].get(
                "sample_counts"
            ):
                raise AssertionError(
                    f"Sample counts mismatch for {split_name} in {model_id}: "
                    f"{splits[split_name].get('sample_counts')} != "
                    f"{ref['splits'][split_name].get('sample_counts')}"
                )


def audit_targetcold_reference(
    *,
    ref_dir: Path = FULL_REF_ARTIFACT_DIR,
    seed_dirs: Sequence[Path],
    pairs_path: Path = FULL_EMBEDDING_DIR / "sampled_pairs.parquet",
) -> dict:
    """Diff targetcold config, scaler, sample counts, and partitions across reference and seeds."""
    ref_manifest = json.loads((ref_dir / "manifest.json").read_text(encoding="utf-8"))
    seed_manifests = [
        json.loads((d / "manifest.json").read_text(encoding="utf-8")) for d in seed_dirs
    ]
    validate_manifests_consistent(
        [ref_manifest, *seed_manifests],
        expected_caps={"train": None, "calib": None, "test": None},
        check_artifact_version=False,
    )

    ref_metrics = json.loads((ref_dir / "metrics_targetcold.json").read_text(encoding="utf-8"))
    ref_scaler = joblib.load(ref_dir / "scaler_targetcold.joblib")

    max_mean_diff = 0.0
    max_scale_diff = 0.0
    seed_rows = []
    for sdir, sman in zip(seed_dirs, seed_manifests):
        smetrics = json.loads((sdir / "metrics_targetcold.json").read_text(encoding="utf-8"))
        sscaler = joblib.load(sdir / "scaler_targetcold.joblib")
        max_mean_diff = max(
            max_mean_diff,
            float(np.max(np.abs(ref_scaler.mean_ - sscaler.mean_))),
        )
        max_scale_diff = max(
            max_scale_diff,
            float(np.max(np.abs(ref_scaler.scale_ - sscaler.scale_))),
        )
        if smetrics["sample_counts"] != ref_metrics["sample_counts"]:
            raise AssertionError("targetcold sample_counts mismatch")
        if smetrics["training"]["class_counts_train"] != ref_metrics["training"]["class_counts_train"]:
            raise AssertionError("targetcold class_counts_train mismatch")
        seed_rows.append(
            {
                "seed": int(sman["seed"]),
                "model_id": sman["model_id"],
                "best_epoch": int(smetrics["training"]["best_epoch"]),
                "best_val_auc": float(smetrics["training"]["best_validation_score"]),
                "test_roc_auc": float(smetrics["test_metrics"]["roc_auc"]),
                "test_accuracy": float(smetrics["test_metrics"]["accuracy"]),
            }
        )

    pairs = pd.read_parquet(pairs_path, columns=["split", "partition", "accession", "pik"])
    tc = pairs.loc[pairs["split"].eq("targetcold")]
    partition_profile = {}
    for part in ("train", "calib", "test"):
        sub = tc.loc[tc["partition"].eq(part)]
        partition_profile[part] = {
            "rows": int(len(sub)),
            "unique_proteins": int(sub["accession"].nunique()),
            "unique_compounds": int(sub["pik"].nunique()),
        }

    seed_aucs = [row["test_roc_auc"] for row in seed_rows]
    auc_stats = summarize_values(seed_aucs)
    return {
        "reference_model_id": ref_manifest["model_id"],
        "reference_seed": int(ref_manifest["seed"]),
        "reference_best_epoch": int(ref_metrics["training"]["best_epoch"]),
        "reference_best_val_auc": float(ref_metrics["training"]["best_validation_score"]),
        "reference_test_roc_auc": float(ref_metrics["test_metrics"]["roc_auc"]),
        "reference_test_accuracy": float(ref_metrics["test_metrics"]["accuracy"]),
        "five_seed_test_roc_auc_mean": auc_stats["mean"],
        "five_seed_test_roc_auc_std": auc_stats["std"],
        "five_seed_test_roc_auc_min": auc_stats["min"],
        "five_seed_test_roc_auc_max": auc_stats["max"],
        "config_and_counts_identical": True,
        "scaler_max_abs_mean_diff": max_mean_diff,
        "scaler_max_abs_scale_diff": max_scale_diff,
        "sampled_pairs_sha256": _sha256(pairs_path),
        "partition_profile": partition_profile,
        "seed_runs": seed_rows,
    }


def run_targetcold_disjoint_val_check(
    *,
    seed: int = 42,
    batch_size: int = 2048,
    pairs_path: Path = FULL_EMBEDDING_DIR / "sampled_pairs.parquet",
    embedding_dir: Path = FULL_EMBEDDING_DIR,
    out_path: Path = DISJOINT_CHECK_PATH,
) -> dict:
    """Train one targetcold head with a protein-disjoint 10% validation fold."""
    import copy

    torch = fv._require_torch()
    nn = torch.nn
    torch.manual_seed(seed)
    np.random.seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    pairs = pd.read_parquet(pairs_path)
    tc = pairs.loc[pairs["split"].eq("targetcold")].reset_index(drop=True)
    train_df = tc.loc[tc["partition"].eq("train")].reset_index(drop=True)
    calib_df = tc.loc[tc["partition"].eq("calib")].reset_index(drop=True)
    test_df = tc.loc[tc["partition"].eq("test")].reset_index(drop=True)

    compound_index, compound_vectors = tfv._load_npz_arrays(
        embedding_dir / "compound_embeddings.npz"
    )
    protein_index, protein_vectors = tfv._load_npz_arrays(
        embedding_dir / "protein_embeddings.npz"
    )
    compound_tensor = torch.from_numpy(compound_vectors).to(device)
    protein_tensor = torch.from_numpy(protein_vectors).to(device)

    all_train_c, all_train_p, all_train_y = tfv._pairs_to_indices(
        train_df, compound_index, protein_index
    )
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.1, random_state=seed)
    train_pos, val_pos = next(
        splitter.split(all_train_c, all_train_y, groups=train_df["accession"].to_numpy())
    )
    train_proteins = set(train_df.iloc[train_pos]["accession"].astype(str))
    val_proteins = set(train_df.iloc[val_pos]["accession"].astype(str))
    if train_proteins & val_proteins:
        raise AssertionError("Protein overlap detected in disjoint validation split.")

    train_c, train_p, train_y_np = (
        all_train_c[train_pos],
        all_train_p[train_pos],
        all_train_y[train_pos],
    )
    val_c, val_p, val_y_np = (
        all_train_c[val_pos],
        all_train_p[val_pos],
        all_train_y[val_pos],
    )

    scaler = tfv._fit_scaler_indexed(
        train_c, train_p, compound_vectors, protein_vectors
    )
    mean_t, scale_t = tfv._scaler_tensors(scaler, device)

    train_c_t = torch.from_numpy(train_c).to(device)
    train_p_t = torch.from_numpy(train_p).to(device)
    train_y_t = torch.from_numpy(train_y_np).to(device)

    model = fv.build_head().to(device)
    counts = np.bincount(train_y_np, minlength=2).astype(float)
    weights = torch.tensor(
        len(train_y_np) / (2.0 * np.maximum(counts, 1.0)), dtype=torch.float32
    ).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    best_state = copy.deepcopy(model.state_dict())
    best_score = -np.inf
    best_epoch = 0
    stale = 0
    history = []
    n_train = len(train_y_np)
    for epoch in range(1, tfv.EPOCHS + 1):
        model.train()
        total_loss = 0.0
        perm = torch.randperm(n_train, device=device)
        for start in range(0, n_train, batch_size):
            idx = perm[start : start + batch_size]
            batch_x = torch.cat(
                [compound_tensor[train_c_t[idx]], protein_tensor[train_p_t[idx]]], dim=1
            )
            batch_x = (batch_x - mean_t) / scale_t
            batch_y = train_y_t[idx]
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(batch_x), batch_y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(idx)

        val_logits = tfv._predict_logits_indexed(
            model, val_c, val_p, compound_tensor, protein_tensor, mean_t, scale_t, device
        )
        val_probs = tfv._probabilities(val_logits, 1.0)[:, 1]
        val_auc = float(roc_auc_score(val_y_np, val_probs))
        val_loss = float(log_loss(val_y_np, val_probs, labels=[0, 1]))
        history.append(
            {
                "epoch": epoch,
                "train_loss": total_loss / max(n_train, 1),
                "disjoint_val_auc": val_auc,
                "disjoint_val_log_loss": val_loss,
            }
        )
        print(
            f"[targetcold disjoint-val] epoch {epoch:02d} "
            f"train_loss={history[-1]['train_loss']:.4f} "
            f"disjoint_val_auc={val_auc:.4f} val_log_loss={val_loss:.4f}",
            flush=True,
        )
        if val_auc > best_score + 1e-5:
            best_score = val_auc
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            stale = 0
        else:
            stale += 1
            if stale >= tfv.PATIENCE:
                print(
                    f"[targetcold disjoint-val] Early stop at epoch {epoch}; best epoch {best_epoch}.",
                    flush=True,
                )
                break

    model.load_state_dict(best_state)
    model.eval()
    calib_c, calib_p, calib_labels = tfv._pairs_to_indices(
        calib_df, compound_index, protein_index
    )
    calib_logits = tfv._predict_logits_indexed(
        model, calib_c, calib_p, compound_tensor, protein_tensor, mean_t, scale_t, device
    )
    fit_idx, conformal_idx = train_test_split(
        np.arange(len(calib_labels)),
        test_size=0.5,
        random_state=seed,
        stratify=calib_labels,
    )
    temperature = tfv.fit_temperature(calib_logits[fit_idx], calib_labels[fit_idx])
    conformal_probs = tfv._probabilities(calib_logits[conformal_idx], temperature)
    conformal_labels = calib_labels[conformal_idx]

    test_c, test_p, test_labels = tfv._pairs_to_indices(
        test_df, compound_index, protein_index
    )
    test_logits = tfv._predict_logits_indexed(
        model, test_c, test_p, compound_tensor, protein_tensor, mean_t, scale_t, device
    )
    test_probs = tfv._probabilities(test_logits, temperature)
    mondrian_included, _ = mondrian_conformal_prediction_sets(
        conformal_probs, conformal_labels, test_probs, alpha=tfv.ALPHA
    )
    mondrian_cov = coverage_by_class(mondrian_included, test_labels)
    metrics = tfv.classification_metrics(test_labels, test_probs)

    result = {
        "seed": seed,
        "split": "targetcold",
        "validation_strategy": "protein_disjoint_group_shuffle_10pct",
        "train_rows": int(len(train_y_np)),
        "val_rows": int(len(val_y_np)),
        "train_unique_proteins": len(train_proteins),
        "val_unique_proteins": len(val_proteins),
        "protein_overlap": len(train_proteins & val_proteins),
        "best_epoch": best_epoch,
        "epochs_ran": len(history),
        "best_disjoint_val_auc": float(best_score),
        "temperature": float(temperature),
        "test_roc_auc": float(metrics["roc_auc"]),
        "test_accuracy": float(metrics["accuracy"]),
        "test_balanced_accuracy": float(metrics["balanced_accuracy"]),
        "mondrian_coverage_percent": float(mondrian_cov["empirical_coverage_percent"]),
        "history": history,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def summarize_values(values: Sequence[float]) -> dict[str, float | int]:
    """Compute count, mean, sample SD (ddof=1), min, and max."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0:
        raise ValueError("Cannot summarize an empty sequence.")
    std = float(np.std(arr, ddof=1)) if arr.size > 1 else 0.0
    return {
        "n": int(arr.size),
        "mean": float(np.mean(arr)),
        "std": std,
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
    }


def aggregate_experiment(
    seed_manifests: Sequence[dict],
    splits: Sequence[str] = fv.SPLITS,
) -> dict:
    """Aggregate per-seed manifests into per-split observed spread statistics."""
    per_seed = []
    for manifest in seed_manifests:
        split_entries = {}
        manifest_splits = manifest.get("splits") or {}
        for split in splits:
            entry = manifest_splits[split]
            split_entries[split] = {
                **{metric: float(entry[metric]) for metric in METRICS},
                "sample_counts": entry.get("sample_counts"),
                "temperature": float(entry["temperature"]),
                "mean_prediction_set_size": float(entry["mean_prediction_set_size"]),
                "empty_set_count": int(entry["empty_set_count"]),
            }
        per_seed.append(
            {
                "seed": int(manifest["seed"]),
                "model_id": str(manifest["model_id"]),
                "created_utc": str(manifest.get("created_utc", "")),
                "sample_caps": manifest.get("sample_caps"),
                "splits": split_entries,
            }
        )

    summary = {}
    for split in splits:
        split_summary = {}
        for metric in METRICS:
            vals = [row["splits"][split][metric] for row in per_seed]
            split_summary[metric] = summarize_values(vals)
        summary[split] = split_summary

    return {
        "n_seeds": len(per_seed),
        "seeds": [row["seed"] for row in per_seed],
        "ddof": 1,
        "summary": summary,
        "per_seed": per_seed,
    }


def _fmt_stat(stat: dict[str, float | int], metric: str) -> str:
    if metric == "mondrian_coverage_percent":
        return (
            f"{stat['mean']:.2f} / {stat['std']:.2f} "
            f"[{stat['min']:.2f}, {stat['max']:.2f}]"
        )
    if metric in {"accuracy", "balanced_accuracy"}:
        return (
            f"{100.0 * stat['mean']:.2f}% / {100.0 * stat['std']:.2f}% "
            f"[{100.0 * stat['min']:.2f}%, {100.0 * stat['max']:.2f}%]"
        )
    return (
        f"{stat['mean']:.4f} / {stat['std']:.4f} "
        f"[{stat['min']:.4f}, {stat['max']:.4f}]"
    )


def _fmt_cell(value: float, metric: str) -> str:
    if metric == "mondrian_coverage_percent":
        return f"{value:.2f}%"
    if metric in {"accuracy", "balanced_accuracy"}:
        return f"{100.0 * value:.2f}%"
    return f"{value:.4f}"


def _render_experiment_section(title: str, subtitle: str, exp: dict) -> list[str]:
    lines = [f"## {title}", "", subtitle, ""]
    lines.extend(
        [
            "### Observed spread across seeds (mean / SD [min, max], `ddof=1`)",
            "",
            "| Split | Test ROC-AUC | Accuracy | Balanced accuracy | Mondrian coverage (%) |",
            "|---|---|---|---|---|",
        ]
    )
    for split in fv.SPLITS:
        s = exp["summary"][split]
        lines.append(
            f"| `{split}` | {_fmt_stat(s['roc_auc'], 'roc_auc')} | "
            f"{_fmt_stat(s['accuracy'], 'accuracy')} | "
            f"{_fmt_stat(s['balanced_accuracy'], 'balanced_accuracy')} | "
            f"{_fmt_stat(s['mondrian_coverage_percent'], 'mondrian_coverage_percent')} |"
        )

    lines.extend(["", "### Per-seed runs", ""])
    lines.extend(
        [
            "| Seed | Model ID | Split | Test ROC-AUC | Accuracy | Balanced acc. | Mondrian cov. |",
            "|---:|---|---|---:|---:|---:|---:|",
        ]
    )
    for row in exp["per_seed"]:
        for split in fv.SPLITS:
            sp = row["splits"][split]
            lines.append(
                f"| {row['seed']} | `{row['model_id']}` | `{split}` | "
                f"{_fmt_cell(sp['roc_auc'], 'roc_auc')} | "
                f"{_fmt_cell(sp['accuracy'], 'accuracy')} | "
                f"{_fmt_cell(sp['balanced_accuracy'], 'balanced_accuracy')} | "
                f"{_fmt_cell(sp['mondrian_coverage_percent'], 'mondrian_coverage_percent')} |"
            )
    lines.append("")
    return lines


def render_variance_markdown(report: dict) -> str:
    """Format multi-seed variance results into a concise Markdown report."""
    lines = [
        "# Fusion V1 Multi-Seed Variance Analysis",
        "",
        f"Generated UTC: `{report['generated_utc']}`",
        "",
        "> [!NOTE]",
        "> With finite seed counts (`n = 5` for Experiment A, `n = 20` for Experiment B), "
        "the sample standard deviation (`ddof=1`) is an estimate of spread, not a formal confidence interval. "
        "All statistics below report the **observed spread (mean, SD, min, max) across seeds**.",
        "",
    ]

    if "experiment_a_full_dataset" in report:
        exp_a = report["experiment_a_full_dataset"]
        n_a = exp_a["n_seeds"]
        lines.extend(
            _render_experiment_section(
                f"Experiment A — Full Dataset (Seeds 1–{n_a})",
                (
                    f"Trained on all valid Network 1 pairs reusing cached embeddings in "
                    f"`outputs/fusion_v1_full/`. Measures **model + calibration seed variance** "
                    f"on fixed full test partitions. Existing seed-42 run `{FULL_REF_MODEL_ID}` "
                    f"is preserved untouched, excluded from the `n = {n_a}` statistics, and "
                    f"reported alongside the 5-seed mean below."
                ),
                exp_a,
            )
        )

    if "targetcold_audit" in report:
        audit = report["targetcold_audit"]
        prof = audit["partition_profile"]
        lines.extend(
            [
                "### Target-Cold Discrepancy Audit (`0.8920` Reference vs. `0.9024` 5-Seed Mean)",
                "",
                f"- **Reference run (`{audit['reference_model_id']}`, seed {audit['reference_seed']}):** "
                f"test ROC-AUC `{audit['reference_test_roc_auc']:.4f}`, accuracy `{100*audit['reference_test_accuracy']:.2f}%` (`best_epoch={audit['reference_best_epoch']}`).",
                f"- **Five-seed summary (seeds 1–5):** test ROC-AUC mean `{audit['five_seed_test_roc_auc_mean']:.4f}`, "
                f"SD `{audit['five_seed_test_roc_auc_std']:.4f}`, range `[{audit['five_seed_test_roc_auc_min']:.4f}, {audit['five_seed_test_roc_auc_max']:.4f}]`.",
                f"- **Config, scaler, and partition parity:** `config_and_counts_identical={audit['config_and_counts_identical']}`, "
                f"`scaler_max_abs_mean_diff={audit['scaler_max_abs_mean_diff']:.2e}`, "
                f"`scaler_max_abs_scale_diff={audit['scaler_max_abs_scale_diff']:.2e}`, "
                f"`sampled_pairs_sha256={audit['sampled_pairs_sha256'][:16]}...`.",
                f"- **Why `targetcold` varies more across seeds:** `targetcold` test (`{prof['test']['rows']:,}` rows) spans only "
                f"**{prof['test']['unique_proteins']:,} unique unseen proteins** (`train` has `{prof['train']['unique_proteins']:,}`, "
                f"`calib` has `{prof['calib']['unique_proteins']:,}`), and checkpoint selection monitors a random in-distribution 90/10 validation split (`val_auc` ~0.986–0.987) rather than a protein-disjoint validation set.",
                "",
            ]
        )

    if "targetcold_disjoint_val_check" in report:
        chk = report["targetcold_disjoint_val_check"]
        lines.extend(
            [
                "### Cheap Diagnostic Check: Protein-Disjoint Validation Fold on `targetcold` (Seed 42)",
                "",
                f"- **Validation split:** `{chk['val_unique_proteins']}` held-out proteins (`{chk['val_rows']:,}` rows) disjoint from `{chk['train_unique_proteins']}` training proteins (`{chk['train_rows']:,}` rows, overlap = `{chk['protein_overlap']}`).",
                f"- **Early stopping & generalization:** stopped at epoch `{chk['best_epoch']}` (of `{chk['epochs_ran']}` ran) with `best_disjoint_val_auc={chk['best_disjoint_val_auc']:.4f}` (vs. ~0.9868 in-distribution val AUC).",
                f"- **Held-out test metrics:** ROC-AUC `{chk['test_roc_auc']:.4f}`, accuracy `{100*chk['test_accuracy']:.2f}%`, balanced accuracy `{100*chk['test_balanced_accuracy']:.2f}%`, Mondrian coverage `{chk['mondrian_coverage_percent']:.2f}%`.",
                "",
            ]
        )

    if "experiment_b_pilot_5k" in report:
        exp_b = report["experiment_b_pilot_5k"]
        n_b = exp_b["n_seeds"]
        t_stat = exp_b["summary"]["temporal"]["roc_auc"]
        in_range_repro = t_stat["min"] <= PILOT_REPRO_TEMPORAL_AUC <= t_stat["max"]
        in_range_recorded = t_stat["min"] <= PILOT_RECORDED_TEMPORAL_AUC <= t_stat["max"]
        lines.extend(
            _render_experiment_section(
                f"Experiment B — 5k Row-Capped Pilot (Seeds 1–{n_b})",
                (
                    f"Trained with fresh stratified `5,000 / 1,000 / 2,000` samples per seed "
                    f"(matching the original pilot caps) using precomputed embeddings. Measures "
                    f"**row-sampling + model + calibration variance** across `{n_b}` seeds."
                ),
                exp_b,
            )
        )
        lines.extend(
            [
                f"### Temporal Pilot Discrepancy Check (`0.6465` vs. `0.7084`, `n = {n_b}`)",
                "",
                f"- Observed {n_b}-seed `temporal` test ROC-AUC range: "
                f"`[{t_stat['min']:.4f}, {t_stat['max']:.4f}]` "
                f"(mean `{t_stat['mean']:.4f}`, SD `{t_stat['std']:.4f}`).",
                f"- Seed-42 local 5k reproduction (`{PILOT_REPRO_TEMPORAL_AUC:.4f}`): "
                f"{'inside' if in_range_repro else 'outside'} the observed {n_b}-seed pilot range.",
                f"- Original recorded Week 12 pilot (`{PILOT_RECORDED_TEMPORAL_AUC:.4f}`): "
                f"{'inside' if in_range_recorded else 'outside'} the observed {n_b}-seed pilot range.",
                "",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


def _log(log_file, message: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    line = f"[{stamp}] {message}"
    print(line, flush=True)
    log_file.write(line + "\n")
    log_file.flush()


def _run_seed_subprocess(
    *,
    seed: int,
    model_id: str,
    artifact_dir: Path,
    cache_dir: Path,
    train_cap: int,
    calib_cap: int,
    test_cap: int,
    reuse_pairs: bool,
    log_file,
) -> dict:
    cmd = [
        sys.executable,
        "-u",
        "-m",
        "src.model.train_fusion_v1_reproduction",
        "--artifact-dir",
        str(artifact_dir),
        "--cache-dir",
        str(cache_dir),
        "--embedding-dir",
        str(FULL_EMBEDDING_DIR),
        "--model-id",
        model_id,
        "--seed",
        str(seed),
        "--train-cap",
        str(train_cap),
        "--calib-cap",
        str(calib_cap),
        "--test-cap",
        str(test_cap),
        "--train-batch-size",
        "2048",
        "--skip-cache-summary",
    ]
    if reuse_pairs:
        cmd.append("--reuse-pairs")

    _log(log_file, f"Starting {model_id}: {' '.join(cmd)}")
    proc = subprocess.Popen(
        cmd,
        cwd=str(config.ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    for raw_line in proc.stdout:
        text = raw_line.rstrip("\r\n")
        print(text, flush=True)
        log_file.write(text + "\n")
        log_file.flush()
    code = proc.wait()
    if code != 0:
        raise RuntimeError(f"Training failed for {model_id} with exit code {code}")

    manifest_path = artifact_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _log(log_file, f"Finished {model_id} -> {manifest_path}")
    return manifest


def _load_or_run_seed(
    *,
    seed: int,
    model_id: str,
    artifact_dir: Path,
    cache_dir: Path,
    train_cap: int,
    calib_cap: int,
    test_cap: int,
    reuse_pairs: bool,
    reuse_existing: bool,
    log_file,
) -> dict:
    manifest_path = artifact_dir / "manifest.json"
    if reuse_existing and manifest_path.exists() and fv.artifact_status(artifact_dir).available:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        _log(log_file, f"Reusing existing seed={seed} manifest {manifest['model_id']} from {manifest_path}")
        return manifest
    return _run_seed_subprocess(
        seed=seed,
        model_id=model_id,
        artifact_dir=artifact_dir,
        cache_dir=cache_dir,
        train_cap=train_cap,
        calib_cap=calib_cap,
        test_cap=test_cap,
        reuse_pairs=reuse_pairs,
        log_file=log_file,
    )


def run_experiments(
    *,
    full_seeds: Sequence[int] = SEEDS,
    pilot_seeds: Sequence[int] = PILOT_SEEDS,
    mode: str = "both",
    reuse_existing: bool = True,
    run_disjoint_check: bool = True,
    log_path: Path = LOG_PATH,
    report_json_path: Path = REPORT_JSON,
    report_md_path: Path = REPORT_MD,
) -> dict:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "project": "TrustDTI",
        "generated_utc": _utc_now(),
        "reference_full_model_id": FULL_REF_MODEL_ID,
        "note": (
            "Observed spread across seeds (mean, sample SD with ddof=1, min, max). "
            "Not a confidence interval."
        ),
    }

    with log_path.open("a", encoding="utf-8") as log_file:
        _log(
            log_file,
            f"=== Starting Fusion V1 variance run (mode={mode}, full_seeds={list(full_seeds)}, "
            f"pilot_seeds={list(pilot_seeds)}, reuse_existing={reuse_existing}) ===",
        )

        if mode in {"both", "pilot"}:
            pilot_manifests = []
            for seed in pilot_seeds:
                model_id = f"fusion-v1-pilot-seed{seed}-{_utc_stamp()}"
                manifest = _load_or_run_seed(
                    seed=seed,
                    model_id=model_id,
                    artifact_dir=PILOT_SEEDS_ARTIFACT_ROOT / f"seed_{seed}",
                    cache_dir=PILOT_SEEDS_CACHE_ROOT / f"seed_{seed}",
                    train_cap=5_000,
                    calib_cap=1_000,
                    test_cap=2_000,
                    reuse_pairs=False,
                    reuse_existing=reuse_existing,
                    log_file=log_file,
                )
                pilot_manifests.append(manifest)
            validate_manifests_consistent(
                pilot_manifests,
                expected_caps={"train": 5_000, "calib": 1_000, "test": 2_000},
            )
            _log(log_file, f"Verified manifest consistency across all {len(pilot_manifests)} pilot seeds.")
            report["experiment_b_pilot_5k"] = aggregate_experiment(pilot_manifests)
            report["experiment_b_pilot_5k"]["temporal_comparison"] = {
                "recorded_week12_temporal_roc_auc": PILOT_RECORDED_TEMPORAL_AUC,
                "local_seed42_repro_temporal_roc_auc": PILOT_REPRO_TEMPORAL_AUC,
            }

        if mode in {"both", "full"}:
            full_manifests = []
            full_dirs = []
            for seed in full_seeds:
                sdir = FULL_SEEDS_ARTIFACT_ROOT / f"seed_{seed}"
                full_dirs.append(sdir)
                model_id = f"fusion-v1-full-seed{seed}-{_utc_stamp()}"
                manifest = _load_or_run_seed(
                    seed=seed,
                    model_id=model_id,
                    artifact_dir=sdir,
                    cache_dir=FULL_EMBEDDING_DIR,
                    train_cap=0,
                    calib_cap=0,
                    test_cap=0,
                    reuse_pairs=True,
                    reuse_existing=reuse_existing,
                    log_file=log_file,
                )
                full_manifests.append(manifest)
            validate_manifests_consistent(
                full_manifests,
                expected_caps={"train": None, "calib": None, "test": None},
            )
            _log(log_file, f"Verified manifest consistency across all {len(full_manifests)} full seeds.")
            report["experiment_a_full_dataset"] = aggregate_experiment(full_manifests)
            report["targetcold_audit"] = audit_targetcold_reference(seed_dirs=full_dirs)
            _log(
                log_file,
                f"Target-cold audit passed: ref={report['targetcold_audit']['reference_test_roc_auc']:.4f}, "
                f"5-seed mean={report['targetcold_audit']['five_seed_test_roc_auc_mean']:.4f}, "
                f"scaler diff={report['targetcold_audit']['scaler_max_abs_mean_diff']:.2e}",
            )

        if run_disjoint_check:
            _log(log_file, "Running cheap targetcold protein-disjoint validation check (seed=42)...")
            disjoint = run_targetcold_disjoint_val_check()
            report["targetcold_disjoint_val_check"] = disjoint
            _log(
                log_file,
                f"Finished targetcold disjoint-val check: best_epoch={disjoint['best_epoch']}, "
                f"disjoint_val_auc={disjoint['best_disjoint_val_auc']:.4f}, "
                f"test_roc_auc={disjoint['test_roc_auc']:.4f}",
            )

        report["generated_utc"] = _utc_now()
        report_json_path.parent.mkdir(parents=True, exist_ok=True)
        report_json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report_md_path.write_text(render_variance_markdown(report), encoding="utf-8")
        _log(log_file, f"Wrote variance reports: {report_json_path} and {report_md_path}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("both", "full", "pilot"), default="both")
    parser.add_argument("--full-seeds", type=int, nargs="+", default=list(SEEDS))
    parser.add_argument("--pilot-seeds", type=int, nargs="+", default=list(PILOT_SEEDS))
    parser.add_argument("--reuse-existing", action="store_true")
    parser.add_argument("--skip-disjoint-check", action="store_true")
    parser.add_argument("--log-path", type=Path, default=LOG_PATH)
    parser.add_argument("--report-json", type=Path, default=REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=REPORT_MD)
    args = parser.parse_args()
    run_experiments(
        full_seeds=args.full_seeds,
        pilot_seeds=args.pilot_seeds,
        mode=args.mode,
        reuse_existing=args.reuse_existing,
        run_disjoint_check=not args.skip_disjoint_check,
        log_path=args.log_path,
        report_json_path=args.report_json,
        report_md_path=args.report_md,
    )


if __name__ == "__main__":
    main()
