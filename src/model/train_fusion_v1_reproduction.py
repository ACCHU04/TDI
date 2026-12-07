"""Train a local Fusion V1 reproduction from Network 1.

The missing Week 12 package cannot be recovered from this checkout, so this
script trains a fresh, clearly-labelled local reproduction using the documented
ChemBERTa + ESM-2 feature design. It is a row-capped pilot, not the original
Week 12 checkpoint and not external validation.

Run from the repository root:
    .\\.venv\\Scripts\\python.exe -m src.model.train_fusion_v1_reproduction
"""

from __future__ import annotations

import argparse
import copy
import gc
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from src import config
from src.model import fusion_v1 as fv
from src.model.class_conditional_conformal import (
    coverage_by_class,
    mondrian_conformal_prediction_sets,
)
from src.model.evaluate_dti_baseline import (
    split_conformal_prediction_sets,
    stratified_cap,
)

NETWORK1 = config.PROCESSED / "network1_v1.parquet"
COMPOUNDS = config.INTERIM / "compounds_standardized.parquet"
SEQUENCES = config.INTERIM / "uniprot_human_sequences.parquet"
SPLIT_COLUMNS = {
    "random": "split_random",
    "drugcold": "split_drugcold",
    "targetcold": "split_targetcold",
    "temporal": "split_temporal",
}
SAMPLE_CAPS = {"train": 5_000, "calib": 1_000, "test": 2_000}
ALPHA = 0.1
SEED = 42
EPOCHS = 40
PATIENCE = 8
BATCH_SIZE = 256
LABEL_TO_INT = {"INACTIVE": 0, "ACTIVE": 1}


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _jsonable(value):
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    return value


def _canonicalize_unique(compounds: pd.DataFrame) -> tuple[dict[str, str], set[str]]:
    """Canonicalize each unique compound once, returning valid SMILES and invalid keys."""
    smiles_by_key: dict[str, str] = {}
    invalid_keys: set[str] = set()
    for pik, raw_smiles in zip(compounds["parent_inchikey"], compounds["parent_smiles"]):
        key = str(pik)
        try:
            smiles_by_key[key] = fv.canonicalize_smiles(raw_smiles)
        except ValueError:
            invalid_keys.add(key)
    return smiles_by_key, invalid_keys


def _validate_unique_sequences(sequences: pd.DataFrame) -> tuple[dict[str, str], set[str]]:
    """Validate each unique protein sequence once."""
    seq_by_key: dict[str, str] = {}
    invalid_keys: set[str] = set()
    for acc, raw_seq in zip(sequences["accession"], sequences["sequence"]):
        key = str(acc)
        try:
            seq_by_key[key] = fv.validate_sequence(raw_seq)
        except ValueError:
            invalid_keys.add(key)
    return seq_by_key, invalid_keys


def load_pairs(
    seed: int,
    caps: dict[str, int] | None = None,
    prevalidated_piks: set[str] | None = None,
    prevalidated_accs: set[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, str], dict[str, str]]:
    """Join measured pairs to SMILES/sequences and sample or keep full partitions."""
    active_caps = caps if caps is not None else SAMPLE_CAPS
    required = ["pik", "accession", "label", *SPLIT_COLUMNS.values()]
    network = pd.read_parquet(NETWORK1, columns=required)

    if prevalidated_piks is not None and prevalidated_accs is not None:
        smiles_by_key = {}
        sequence_by_key = {}
        before = len(network)
        valid_mask = (
            network["pik"].astype(str).isin(prevalidated_piks)
            & network["accession"].astype(str).isin(prevalidated_accs)
        )
        network = network.loc[valid_mask].copy()
        dropped = before - len(network)
        if dropped:
            print(f"Dropped {dropped:,} rows not present in prevalidated embedding cache.")
    else:
        compounds = pd.read_parquet(
            COMPOUNDS, columns=["parent_inchikey", "parent_smiles"]
        ).drop_duplicates("parent_inchikey")
        compounds = compounds.loc[
            compounds["parent_inchikey"].isin(network["pik"]) & compounds["parent_smiles"].notna()
        ]
        smiles_by_key, bad_compounds = _canonicalize_unique(compounds)
        if bad_compounds:
            print(f"Excluded {len(bad_compounds):,} compounds with invalid SMILES.")

        sequences = pd.read_parquet(SEQUENCES, columns=["accession", "sequence"]).drop_duplicates(
            "accession"
        )
        sequences = sequences.loc[
            sequences["accession"].isin(network["accession"]) & sequences["sequence"].notna()
        ]
        sequence_by_key, bad_proteins = _validate_unique_sequences(sequences)
        if bad_proteins:
            print(f"Excluded {len(bad_proteins):,} proteins with invalid sequences.")

        before = len(network)
        valid_mask = (
            network["pik"].astype(str).isin(smiles_by_key)
            & network["accession"].astype(str).isin(sequence_by_key)
        )
        network = network.loc[valid_mask].copy()
        dropped = before - len(network)
        if dropped:
            print(f"Dropped {dropped:,} rows without valid SMILES or sequence.")

    frames = []
    for split, column in SPLIT_COLUMNS.items():
        for partition, cap in active_caps.items():
            part = network.loc[network[column].eq(partition), ["pik", "accession", "label"]]
            if part.empty:
                raise RuntimeError(f"{split}/{partition} is empty.")
            if cap and cap > 0:
                sampled = stratified_cap(part, cap, seed)
            else:
                sampled = part.copy()
            sampled = sampled.assign(split=split, partition=partition)
            frames.append(sampled)
            print(f"{split:10s} {partition:5s}: selected {len(sampled):,}")

    pairs = pd.concat(frames, ignore_index=True)
    pairs["label_int"] = pairs["label"].map(LABEL_TO_INT).astype(np.int8)
    if smiles_by_key:
        used_piks = set(pairs["pik"].astype(str).unique())
        smiles_by_key = {k: v for k, v in smiles_by_key.items() if k in used_piks}
    if sequence_by_key:
        used_accs = set(pairs["accession"].astype(str).unique())
        sequence_by_key = {k: v for k, v in sequence_by_key.items() if k in used_accs}
    return pairs, smiles_by_key, sequence_by_key


def _load_npz(path: Path) -> dict[str, np.ndarray]:
    data = np.load(path, allow_pickle=False)
    keys = data["keys"].tolist()
    vectors = data["vectors"]
    return {str(key): vectors[index] for index, key in enumerate(keys)}


def _save_npz(path: Path, keys: list[str], vectors: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    saver = np.savez if len(keys) > 100_000 else np.savez_compressed
    saver(path, keys=np.asarray(keys), vectors=vectors.astype(np.float32))


def _load_existing_cache(cache_path: Path, seed_path: Path | None) -> dict[str, np.ndarray]:
    if cache_path.exists():
        return _load_npz(cache_path)
    if seed_path is not None and seed_path.exists():
        print(f"Seeding embeddings from {seed_path}")
        return _load_npz(seed_path)
    return {}


def ensure_embeddings(
    compound_keys: list[str],
    protein_keys: list[str],
    smiles_by_key: dict[str, str],
    sequence_by_key: dict[str, str],
    cache_dir: Path,
    force: bool,
    seed_cache_dir: Path | None = None,
    compound_batch_size: int = 256,
    protein_batch_size: int = 8,
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], fv.FusionV1Encoder]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    compound_cache = cache_dir / "compound_embeddings.npz"
    protein_cache = cache_dir / "protein_embeddings.npz"
    print(f"Unique compounds: {len(compound_keys):,}; unique proteins: {len(protein_keys):,}")

    encoder = fv.FusionV1Encoder()
    print(f"Encoder device: {encoder.device}")

    compound_map = (
        {}
        if force
        else _load_existing_cache(
            compound_cache,
            seed_cache_dir / "compound_embeddings.npz" if seed_cache_dir else None,
        )
    )
    missing_compounds = [key for key in compound_keys if key not in compound_map]
    if not missing_compounds and compound_cache.exists():
        print("Using cached compound embeddings.")
    else:
        if missing_compounds:
            started = time.perf_counter()
            print(
                f"Encoding {len(missing_compounds):,} compounds "
                f"(cached: {len(compound_keys) - len(missing_compounds):,})..."
            )
            vectors = encoder.encode_compounds(
                [smiles_by_key[key] for key in missing_compounds],
                batch_size=compound_batch_size,
                verbose=True,
            )
            for key, vector in zip(missing_compounds, vectors):
                compound_map[key] = vector
            print(f"Compound embeddings encoded in {time.perf_counter() - started:.1f}s")
        ordered_vectors = np.stack([compound_map[key] for key in compound_keys]).astype(np.float32)
        _save_npz(compound_cache, compound_keys, ordered_vectors)
        compound_map = {key: ordered_vectors[i] for i, key in enumerate(compound_keys)}

    protein_map = (
        {}
        if force
        else _load_existing_cache(
            protein_cache,
            seed_cache_dir / "protein_embeddings.npz" if seed_cache_dir else None,
        )
    )
    missing_proteins = [key for key in protein_keys if key not in protein_map]
    if not missing_proteins and protein_cache.exists():
        print("Using cached protein embeddings.")
    else:
        if missing_proteins:
            started = time.perf_counter()
            print(
                f"Encoding {len(missing_proteins):,} proteins "
                f"(cached: {len(protein_keys) - len(missing_proteins):,})..."
            )
            vectors = encoder.encode_proteins(
                [sequence_by_key[key] for key in missing_proteins],
                batch_size=protein_batch_size,
                verbose=True,
            )
            for key, vector in zip(missing_proteins, vectors):
                protein_map[key] = vector
            print(f"Protein embeddings encoded in {time.perf_counter() - started:.1f}s")
        ordered_vectors = np.stack([protein_map[key] for key in protein_keys]).astype(np.float32)
        _save_npz(protein_cache, protein_keys, ordered_vectors)
        protein_map = {key: ordered_vectors[i] for i, key in enumerate(protein_keys)}

    return compound_map, protein_map, encoder


def build_features(
    pairs: pd.DataFrame,
    compound_map: dict[str, np.ndarray],
    protein_map: dict[str, np.ndarray],
) -> np.ndarray:
    n_rows = len(pairs)
    features = np.empty((n_rows, fv.INPUT_DIM), dtype=np.float32)
    c_dim = fv.COMPOUND_DIM
    for idx, (pik, acc) in enumerate(zip(pairs["pik"], pairs["accession"])):
        features[idx, :c_dim] = compound_map[str(pik)]
        features[idx, c_dim:] = protein_map[str(acc)]
    if not np.isfinite(features).all():
        raise RuntimeError("Non-finite features produced.")
    return features


def _load_npz_arrays(path: Path) -> tuple[dict[str, int], np.ndarray]:
    data = np.load(path, allow_pickle=False)
    keys = data["keys"].tolist()
    vectors = np.asarray(data["vectors"], dtype=np.float32)
    index = {str(key): i for i, key in enumerate(keys)}
    return index, vectors


def _pairs_to_indices(
    df: pd.DataFrame,
    compound_index: dict[str, int],
    protein_index: dict[str, int],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    c_idx = np.fromiter(
        (compound_index[str(pik)] for pik in df["pik"]),
        dtype=np.int64,
        count=len(df),
    )
    p_idx = np.fromiter(
        (protein_index[str(acc)] for acc in df["accession"]),
        dtype=np.int64,
        count=len(df),
    )
    labels = df["label_int"].to_numpy(dtype=np.int64)
    return c_idx, p_idx, labels


def _gather_chunk(
    c_idx: np.ndarray,
    p_idx: np.ndarray,
    compound_vectors: np.ndarray,
    protein_vectors: np.ndarray,
) -> np.ndarray:
    return np.concatenate(
        [compound_vectors[c_idx], protein_vectors[p_idx]], axis=1
    ).astype(np.float32, copy=False)


def _fit_scaler_indexed(
    c_idx: np.ndarray,
    p_idx: np.ndarray,
    compound_vectors: np.ndarray,
    protein_vectors: np.ndarray,
    chunk_size: int = 100_000,
) -> StandardScaler:
    scaler = StandardScaler()
    for start in range(0, len(c_idx), chunk_size):
        end = start + chunk_size
        chunk = _gather_chunk(
            c_idx[start:end], p_idx[start:end], compound_vectors, protein_vectors
        )
        scaler.partial_fit(chunk)
    return scaler


def _scaler_tensors(scaler: StandardScaler, device):
    torch = fv._require_torch()
    mean = np.asarray(scaler.mean_, dtype=np.float32)
    scale = np.asarray(scaler.scale_, dtype=np.float32)
    scale = np.where(scale == 0.0, 1.0, scale)
    return (
        torch.from_numpy(mean).to(device),
        torch.from_numpy(scale).to(device),
    )


def _predict_logits_indexed(
    model,
    c_idx: np.ndarray,
    p_idx: np.ndarray,
    compound_tensor,
    protein_tensor,
    mean_t,
    scale_t,
    device,
    batch_size: int = 32_768,
) -> np.ndarray:
    torch = fv._require_torch()
    model.eval()
    c_t = torch.from_numpy(c_idx)
    p_t = torch.from_numpy(p_idx)
    chunks = []
    with torch.inference_mode():
        for start in range(0, len(c_idx), batch_size):
            end = start + batch_size
            b_c = c_t[start:end].to(device, non_blocking=True)
            b_p = p_t[start:end].to(device, non_blocking=True)
            batch_x = torch.cat([compound_tensor[b_c], protein_tensor[b_p]], dim=1)
            batch_x = (batch_x - mean_t) / scale_t
            chunks.append(model(batch_x).detach().cpu().numpy())
    return np.concatenate(chunks, axis=0)


def _predict_logits(
    model,
    features: np.ndarray,
    device=None,
    batch_size: int = 16_384,
) -> np.ndarray:
    torch = fv._require_torch()
    target_device = device or next(model.parameters()).device
    model.eval()
    chunks = []
    with torch.inference_mode():
        for start in range(0, len(features), batch_size):
            tensor = torch.from_numpy(
                np.asarray(features[start : start + batch_size], dtype=np.float32)
            ).to(target_device)
            chunks.append(model(tensor).detach().cpu().numpy())
    return np.concatenate(chunks, axis=0)


def _probabilities(logits: np.ndarray, temperature: float) -> np.ndarray:
    scaled = np.asarray(logits, dtype=np.float64) / max(float(temperature), 1e-6)
    scaled = scaled - scaled.max(axis=1, keepdims=True)
    exp = np.exp(scaled)
    return exp / exp.sum(axis=1, keepdims=True)


def train_head_indexed(
    c_idx: np.ndarray,
    p_idx: np.ndarray,
    labels: np.ndarray,
    compound_tensor,
    protein_tensor,
    scaler: StandardScaler,
    seed: int,
    device,
    batch_size: int = BATCH_SIZE,
) -> tuple[object, dict]:
    torch = fv._require_torch()
    nn = torch.nn
    torch.manual_seed(seed)
    np.random.seed(seed)

    train_pos, val_pos = train_test_split(
        np.arange(len(labels)),
        test_size=0.1,
        random_state=seed,
        stratify=labels,
    )
    train_c = torch.from_numpy(c_idx[train_pos]).to(device)
    train_p = torch.from_numpy(p_idx[train_pos]).to(device)
    train_y_np = labels[train_pos]
    train_y = torch.from_numpy(train_y_np).to(device)
    val_c = c_idx[val_pos]
    val_p = p_idx[val_pos]
    val_y = labels[val_pos]

    mean_t, scale_t = _scaler_tensors(scaler, device)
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
    for epoch in range(1, EPOCHS + 1):
        model.train()
        total_loss = 0.0
        perm = torch.randperm(n_train, device=device)
        for start in range(0, n_train, batch_size):
            idx = perm[start : start + batch_size]
            batch_x = torch.cat(
                [compound_tensor[train_c[idx]], protein_tensor[train_p[idx]]], dim=1
            )
            batch_x = (batch_x - mean_t) / scale_t
            batch_y = train_y[idx]
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(batch_x), batch_y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(idx)

        val_logits = _predict_logits_indexed(
            model, val_c, val_p, compound_tensor, protein_tensor, mean_t, scale_t, device
        )
        val_probs = _probabilities(val_logits, 1.0)[:, 1]
        try:
            val_auc = float(roc_auc_score(val_y, val_probs))
        except ValueError:
            val_auc = float("nan")
        val_loss = float(log_loss(val_y, val_probs, labels=[0, 1]))
        score = val_auc if np.isfinite(val_auc) else -val_loss
        history.append(
            {
                "epoch": epoch,
                "train_loss": total_loss / max(n_train, 1),
                "val_auc": val_auc,
                "val_log_loss": val_loss,
            }
        )
        print(
            f"epoch {epoch:02d} train_loss={history[-1]['train_loss']:.4f} "
            f"val_auc={val_auc:.4f} val_log_loss={val_loss:.4f}"
        )
        if score > best_score + 1e-5:
            best_score = score
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            stale = 0
        else:
            stale += 1
            if stale >= PATIENCE:
                print(f"Early stop at epoch {epoch}; best epoch {best_epoch}.")
                break

    model.load_state_dict(best_state)
    model.eval()
    return model, {
        "best_epoch": best_epoch,
        "best_validation_score": best_score,
        "epochs_ran": len(history),
        "history": history,
        "class_counts_train": counts.astype(int).tolist(),
        "class_weights": weights.detach().cpu().numpy().tolist(),
    }


def train_head(
    features: np.ndarray,
    labels: np.ndarray,
    seed: int,
    device=None,
    batch_size: int = BATCH_SIZE,
) -> tuple[object, dict]:
    torch = fv._require_torch()
    nn = torch.nn
    torch.manual_seed(seed)
    np.random.seed(seed)
    target_device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")

    train_x, val_x, train_y, val_y = train_test_split(
        features,
        labels,
        test_size=0.1,
        random_state=seed,
        stratify=labels,
    )
    dataset = torch.utils.data.TensorDataset(
        torch.from_numpy(np.asarray(train_x, dtype=np.float32)),
        torch.from_numpy(np.asarray(train_y, dtype=np.int64)),
    )
    loader = torch.utils.data.DataLoader(
        dataset, batch_size=batch_size, shuffle=True, num_workers=0
    )
    model = fv.build_head().to(target_device)
    counts = np.bincount(train_y, minlength=2).astype(float)
    weights = torch.tensor(
        len(train_y) / (2.0 * np.maximum(counts, 1.0)), dtype=torch.float32
    ).to(target_device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    best_state = copy.deepcopy(model.state_dict())
    best_score = -np.inf
    best_epoch = 0
    stale = 0
    history = []
    for epoch in range(1, EPOCHS + 1):
        model.train()
        total_loss = 0.0
        for batch_x, batch_y in loader:
            batch_x = batch_x.to(target_device, non_blocking=True)
            batch_y = batch_y.to(target_device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(batch_x), batch_y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(batch_x)

        val_logits = _predict_logits(model, val_x, device=target_device)
        val_probs = _probabilities(val_logits, 1.0)[:, 1]
        try:
            val_auc = float(roc_auc_score(val_y, val_probs))
        except ValueError:
            val_auc = float("nan")
        val_loss = float(log_loss(val_y, val_probs, labels=[0, 1]))
        score = val_auc if np.isfinite(val_auc) else -val_loss
        history.append(
            {
                "epoch": epoch,
                "train_loss": total_loss / max(len(train_x), 1),
                "val_auc": val_auc,
                "val_log_loss": val_loss,
            }
        )
        print(
            f"epoch {epoch:02d} train_loss={history[-1]['train_loss']:.4f} "
            f"val_auc={val_auc:.4f} val_log_loss={val_loss:.4f}"
        )
        if score > best_score + 1e-5:
            best_score = score
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            stale = 0
        else:
            stale += 1
            if stale >= PATIENCE:
                print(f"Early stop at epoch {epoch}; best epoch {best_epoch}.")
                break

    model.load_state_dict(best_state)
    model = model.cpu()
    model.eval()
    return model, {
        "best_epoch": best_epoch,
        "best_validation_score": best_score,
        "epochs_ran": len(history),
        "history": history,
        "class_counts_train": counts.astype(int).tolist(),
        "class_weights": weights.detach().cpu().numpy().tolist(),
    }


def fit_temperature(logits: np.ndarray, labels: np.ndarray) -> float:
    torch = fv._require_torch()
    functional = torch.nn.functional
    logits_tensor = torch.from_numpy(np.asarray(logits, dtype=np.float32))
    labels_tensor = torch.from_numpy(np.asarray(labels, dtype=np.int64))
    log_temperature = torch.zeros(1, requires_grad=True)
    optimizer = torch.optim.LBFGS(
        [log_temperature],
        lr=0.1,
        max_iter=100,
        line_search_fn="strong_wolfe",
    )

    def closure():
        optimizer.zero_grad(set_to_none=True)
        temperature = torch.exp(log_temperature).clamp(0.05, 20.0)
        loss = functional.cross_entropy(logits_tensor / temperature, labels_tensor)
        loss.backward()
        return loss

    optimizer.step(closure)
    return float(torch.exp(log_temperature).clamp(0.05, 20.0).detach().item())


def classification_metrics(
    labels: np.ndarray, probabilities: np.ndarray
) -> dict:
    predicted = np.argmax(probabilities, axis=1)
    active = probabilities[:, 1]
    metrics = {
        "n_test": int(len(labels)),
        "active_count": int(np.sum(labels == 1)),
        "inactive_count": int(np.sum(labels == 0)),
        "roc_auc": float(roc_auc_score(labels, active)),
        "average_precision": float(average_precision_score(labels, active)),
        "accuracy": float(accuracy_score(labels, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(labels, predicted)),
        "f1": float(f1_score(labels, predicted, zero_division=0)),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "brier_score": float(brier_score_loss(labels, active)),
        "log_loss": float(log_loss(labels, active, labels=[0, 1])),
        "confusion_matrix_labels_inactive_active": confusion_matrix(
            labels, predicted, labels=[0, 1]
        ).tolist(),
    }
    return metrics


def run(args: argparse.Namespace) -> dict:
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    caps = {
        "train": args.train_cap,
        "calib": args.calib_cap,
        "test": args.test_cap,
    }
    pairs_path = args.cache_dir / "sampled_pairs.parquet"
    emb_dir = args.embedding_dir or args.cache_dir
    compound_cache = emb_dir / "compound_embeddings.npz"
    protein_cache = emb_dir / "protein_embeddings.npz"

    compound_index: dict[str, int] | None = None
    compound_vectors: np.ndarray | None = None
    protein_index: dict[str, int] | None = None
    protein_vectors: np.ndarray | None = None

    if (
        args.reuse_pairs
        and pairs_path.exists()
        and compound_cache.exists()
        and protein_cache.exists()
        and not args.force_embeddings
    ):
        print(f"Reusing cached pairs from {pairs_path}")
        pairs = pd.read_parquet(pairs_path)
        encoder = fv.FusionV1Encoder()
        print(f"Encoder device: {encoder.device}")
    elif (
        args.embedding_dir is not None
        and compound_cache.exists()
        and protein_cache.exists()
        and not args.force_embeddings
    ):
        print(f"Loading precomputed embedding index from {emb_dir}")
        compound_index, compound_vectors = _load_npz_arrays(compound_cache)
        protein_index, protein_vectors = _load_npz_arrays(protein_cache)
        pairs, _, _ = load_pairs(
            args.seed,
            caps=caps,
            prevalidated_piks=set(compound_index.keys()),
            prevalidated_accs=set(protein_index.keys()),
        )
        pairs.to_parquet(pairs_path, index=False)
        print(f"Saved pairs table: {pairs_path} ({len(pairs):,} rows)")
        encoder = fv.FusionV1Encoder()
        print(f"Encoder device: {encoder.device}")
    else:
        pairs, smiles_by_key, sequence_by_key = load_pairs(args.seed, caps=caps)
        pairs.to_parquet(pairs_path, index=False)
        print(f"Saved pairs table: {pairs_path} ({len(pairs):,} rows)")
        compound_keys = sorted(smiles_by_key.keys())
        protein_keys = sorted(sequence_by_key.keys())
        compound_map, protein_map, encoder = ensure_embeddings(
            compound_keys=compound_keys,
            protein_keys=protein_keys,
            smiles_by_key=smiles_by_key,
            sequence_by_key=sequence_by_key,
            cache_dir=emb_dir,
            force=args.force_embeddings,
            seed_cache_dir=args.seed_cache_dir,
            compound_batch_size=args.compound_batch_size,
            protein_batch_size=args.protein_batch_size,
        )
        del compound_map, protein_map
        gc.collect()

    if compound_index is None or compound_vectors is None:
        compound_index, compound_vectors = _load_npz_arrays(compound_cache)
    if protein_index is None or protein_vectors is None:
        protein_index, protein_vectors = _load_npz_arrays(protein_cache)
    torch = fv._require_torch()
    device = encoder.device
    compound_tensor = torch.from_numpy(compound_vectors).to(device)
    protein_tensor = torch.from_numpy(protein_vectors).to(device)

    artifact_dir = args.artifact_dir
    artifact_dir.mkdir(parents=True, exist_ok=True)
    is_full = all(v <= 0 for v in caps.values())
    model_prefix = "fusion-v1-full" if is_full else "fusion-v1-reproduction"
    model_id = (
        args.model_id.strip()
        if getattr(args, "model_id", None)
        else f"{model_prefix}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    )
    summary: dict[str, dict] = {}

    for split in fv.SPLITS:
        print(f"\n=== {split} ===")
        split_frame = pairs.loc[pairs["split"].eq(split)].reset_index(drop=True)
        train_df = split_frame.loc[split_frame["partition"].eq("train")]
        calib_df = split_frame.loc[split_frame["partition"].eq("calib")]
        test_df = split_frame.loc[split_frame["partition"].eq("test")]

        train_c, train_p, train_labels = _pairs_to_indices(
            train_df, compound_index, protein_index
        )
        scaler = _fit_scaler_indexed(
            train_c, train_p, compound_vectors, protein_vectors
        )
        model, training = train_head_indexed(
            train_c,
            train_p,
            train_labels,
            compound_tensor,
            protein_tensor,
            scaler,
            args.seed,
            device=device,
            batch_size=args.train_batch_size,
        )
        mean_t, scale_t = _scaler_tensors(scaler, device)

        calib_c, calib_p, calib_labels = _pairs_to_indices(
            calib_df, compound_index, protein_index
        )
        calib_logits = _predict_logits_indexed(
            model, calib_c, calib_p, compound_tensor, protein_tensor, mean_t, scale_t, device
        )

        fit_idx, conformal_idx = train_test_split(
            np.arange(len(calib_labels)),
            test_size=0.5,
            random_state=args.seed,
            stratify=calib_labels,
        )
        temperature = fit_temperature(calib_logits[fit_idx], calib_labels[fit_idx])
        conformal_probs = _probabilities(calib_logits[conformal_idx], temperature)
        conformal_labels = calib_labels[conformal_idx]

        test_c, test_p, test_labels = _pairs_to_indices(
            test_df, compound_index, protein_index
        )
        test_logits = _predict_logits_indexed(
            model, test_c, test_p, compound_tensor, protein_tensor, mean_t, scale_t, device
        )
        model = model.cpu()
        test_probs = _probabilities(test_logits, temperature)

        marginal_included, marginal_q = split_conformal_prediction_sets(
            conformal_probs, conformal_labels, test_probs, alpha=ALPHA
        )
        mondrian_included, mondrian_q = mondrian_conformal_prediction_sets(
            conformal_probs, conformal_labels, test_probs, alpha=ALPHA
        )
        marginal_coverage = coverage_by_class(marginal_included, test_labels)
        mondrian_coverage = coverage_by_class(mondrian_included, test_labels)
        metrics = classification_metrics(test_labels, test_probs)
        calibration = {
            "alpha": ALPHA,
            "temperature": temperature,
            "fit_rows": int(len(fit_idx)),
            "conformal_rows": int(len(conformal_idx)),
            "marginal": {"quantile": float(marginal_q), **marginal_coverage},
            "mondrian": {
                "quantiles": [float(mondrian_q[0]), float(mondrian_q[1])],
                **mondrian_coverage,
            },
        }
        split_metrics = {
            "split": split,
            "model_id": model_id,
            "training": training,
            "sample_counts": {
                "train": int(len(train_df)),
                "calib": int(len(calib_df)),
                "test": int(len(test_df)),
            },
            "test_metrics": metrics,
            "conformal": {
                "marginal": calibration["marginal"],
                "mondrian": calibration["mondrian"],
            },
        }

        torch.save(
            {
                "state_dict": model.state_dict(),
                "input_dim": fv.INPUT_DIM,
                "hidden_dim": fv.HIDDEN_DIM,
                "dropout": fv.DROPOUT,
                "split": split,
                "model_id": model_id,
                "temperature": temperature,
            },
            fv.artifact_paths(split, artifact_dir)["head"],
        )
        joblib.dump(scaler, fv.artifact_paths(split, artifact_dir)["scaler"])
        fv.artifact_paths(split, artifact_dir)["calibration"].write_text(
            json.dumps(_jsonable(calibration), indent=2), encoding="utf-8"
        )
        fv.artifact_paths(split, artifact_dir)["metrics"].write_text(
            json.dumps(_jsonable(split_metrics), indent=2), encoding="utf-8"
        )
        summary[split] = {
            "sample_counts": split_metrics["sample_counts"],
            "accuracy": metrics["accuracy"],
            "roc_auc": metrics["roc_auc"],
            "average_precision": metrics["average_precision"],
            "balanced_accuracy": metrics["balanced_accuracy"],
            "brier_score": metrics["brier_score"],
            "temperature": temperature,
            "marginal_coverage_percent": marginal_coverage["empirical_coverage_percent"],
            "mondrian_coverage_percent": mondrian_coverage["empirical_coverage_percent"],
            "mondrian_inactive_coverage_percent": mondrian_coverage[
                "inactive_coverage_percent"
            ],
            "mondrian_active_coverage_percent": mondrian_coverage[
                "active_coverage_percent"
            ],
            "mean_prediction_set_size": mondrian_coverage["mean_prediction_set_size"],
            "empty_set_count": mondrian_coverage["empty_set_count"],
        }
        print(
            f"{split}: acc={metrics['accuracy']:.4f} "
            f"ROC-AUC={metrics['roc_auc']:.4f} T={temperature:.3f}"
        )
        gc.collect()

    manifest = {
        "artifact_version": fv.ARTIFACT_VERSION,
        "model_id": model_id,
        "created_utc": _now(),
        "not_the_original_week12_checkpoint": True,
        "description": (
            "Locally trained full-dataset ChemBERTa + ESM-2 fusion model. "
            "Not the original Week 12 checkpoint and not external validation."
            if is_full
            else "Locally retrained ChemBERTa + ESM-2 fusion reproduction. "
            "Row-capped pilot; not external validation."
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
        "hidden_dim": fv.HIDDEN_DIM,
        "dropout": fv.DROPOUT,
        "alpha": ALPHA,
        "seed": args.seed,
        "sample_caps": {
            key: (None if val <= 0 else val) for key, val in caps.items()
        },
        "splits": summary,
    }
    (artifact_dir / "manifest.json").write_text(
        json.dumps(_jsonable(manifest), indent=2), encoding="utf-8"
    )
    if not getattr(args, "skip_cache_summary", False):
        (args.cache_dir / "training_summary.json").write_text(
            json.dumps(_jsonable(manifest), indent=2), encoding="utf-8"
        )
    print(f"\nArtifacts: {artifact_dir}")
    print(f"Manifest: {artifact_dir / 'manifest.json'}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", type=Path, default=fv.ARTIFACT_DIR)
    parser.add_argument("--cache-dir", type=Path, default=fv.CACHE_DIR)
    parser.add_argument("--embedding-dir", type=Path, default=None)
    parser.add_argument("--seed-cache-dir", type=Path, default=None)
    parser.add_argument("--model-id", type=str, default=None)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--train-cap", type=int, default=SAMPLE_CAPS["train"])
    parser.add_argument("--calib-cap", type=int, default=SAMPLE_CAPS["calib"])
    parser.add_argument("--test-cap", type=int, default=SAMPLE_CAPS["test"])
    parser.add_argument("--compound-batch-size", type=int, default=256)
    parser.add_argument("--protein-batch-size", type=int, default=8)
    parser.add_argument("--train-batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--reuse-pairs", action="store_true")
    parser.add_argument("--skip-cache-summary", action="store_true")
    parser.add_argument("--force-embeddings", action="store_true")
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
