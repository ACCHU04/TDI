"""Local Fusion V1 reproduction: encoder, head, calibration and scoring.

This module runs a *locally retrained* ChemBERTa + ESM-2 fusion model. It is not
the missing Week 12 checkpoint. The artifact contract is deliberately explicit so
the app can show an honest unavailable state when weights are absent.

Artifact layout (all gitignored):
    models/fusion_v1_reproduction/
        manifest.json
        fusion_head_<split>.pt
        scaler_<split>.joblib
        calibration_<split>.json
        metrics_<split>.json
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import joblib
import numpy as np
from rdkit import Chem

from src import config

ARTIFACT_DIR = config.ROOT / "models" / "fusion_v1_reproduction"
FULL_ARTIFACT_DIR = config.ROOT / "models" / "fusion_v1_full"


def _latest_walkforward_artifact() -> Path:
    paths = sorted((config.ROOT / "models").glob("fusion_v1_full_walkforward_*"))
    return paths[-1] if paths else config.ROOT / "models" / "fusion_v1_full_walkforward"


WALKFORWARD_ARTIFACT_DIR = _latest_walkforward_artifact()
CACHE_DIR = config.ROOT / "outputs" / "fusion_v1_reproduction"

CHEMBERTA_NAME = "DeepChem/ChemBERTa-77M-MLM"
ESM2_NAME = "facebook/esm2_t6_8M_UR50D"
COMPOUND_DIM = 384
PROTEIN_DIM = 320
INPUT_DIM = COMPOUND_DIM + PROTEIN_DIM
HIDDEN_DIM = 256
DROPOUT = 0.2
MAX_COMPOUND_TOKENS = 128
PROTEIN_CHUNK_RESIDUES = 1022
SPLITS = ("random", "drugcold", "targetcold", "temporal")
LABELS = ("INACTIVE", "ACTIVE")
VALID_AMINO_ACIDS = set("ACDEFGHIKLMNPQRSTVWYBXZJUO")
ARTIFACT_VERSION = "fusion-v1-reproduction-1"


@dataclass(frozen=True)
class ArtifactStatus:
    available: bool
    missing: tuple[str, ...]
    manifest: dict | None = None


def _require_torch():
    try:
        import torch
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "Fusion V1 scoring needs torch and transformers. Install the optional "
            "fusion dependencies before running the scorer."
        ) from exc
    return torch


def build_head(
    input_dim: int = INPUT_DIM,
    hidden_dim: int = HIDDEN_DIM,
    dropout: float = DROPOUT,
):
    """Return the compact MLP head used for a split-specific model."""
    torch = _require_torch()
    nn = torch.nn
    return nn.Sequential(
        nn.Linear(input_dim, hidden_dim),
        nn.ReLU(),
        nn.Dropout(dropout),
        nn.Linear(hidden_dim, 2),
    )


def canonicalize_smiles(smiles: object) -> str:
    text = str(smiles or "").strip()
    if not text:
        raise ValueError("SMILES is empty.")
    molecule = Chem.MolFromSmiles(text)
    if molecule is None:
        raise ValueError("SMILES could not be parsed by RDKit.")
    return Chem.MolToSmiles(molecule, canonical=True)


def validate_sequence(sequence: object) -> str:
    text = "".join(str(sequence or "").split()).upper()
    if not text:
        raise ValueError("Protein sequence is empty.")
    invalid = sorted(set(text) - VALID_AMINO_ACIDS)
    if invalid:
        raise ValueError(f"Protein sequence contains invalid residues: {invalid[:8]}")
    return text


def artifact_paths(split: str, artifact_dir: Path = ARTIFACT_DIR) -> dict[str, Path]:
    if split not in SPLITS:
        raise ValueError(f"Unsupported split: {split}")
    return {
        "manifest": artifact_dir / "manifest.json",
        "head": artifact_dir / f"fusion_head_{split}.pt",
        "scaler": artifact_dir / f"scaler_{split}.joblib",
        "calibration": artifact_dir / f"calibration_{split}.json",
        "metrics": artifact_dir / f"metrics_{split}.json",
    }


def artifact_status(artifact_dir: Path = ARTIFACT_DIR) -> ArtifactStatus:
    missing: list[str] = []
    manifest_path = artifact_dir / "manifest.json"
    if not manifest_path.exists():
        missing.append(manifest_path.name)
    for split in SPLITS:
        paths = artifact_paths(split, artifact_dir)
        for key in ("head", "scaler", "calibration"):
            if not paths[key].exists():
                missing.append(paths[key].name)
    manifest = None
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            manifest = None
            if manifest_path.name not in missing:
                missing.append(manifest_path.name)
    return ArtifactStatus(available=not missing, missing=tuple(missing), manifest=manifest)


def load_manifest(artifact_dir: Path = ARTIFACT_DIR) -> dict | None:
    path = artifact_dir / "manifest.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_calibration(split: str, artifact_dir: Path = ARTIFACT_DIR) -> dict:
    path = artifact_paths(split, artifact_dir)["calibration"]
    return json.loads(path.read_text(encoding="utf-8"))


def load_metrics(split: str, artifact_dir: Path = ARTIFACT_DIR) -> dict:
    path = artifact_paths(split, artifact_dir)["metrics"]
    return json.loads(path.read_text(encoding="utf-8"))


def load_head(
    split: str,
    artifact_dir: Path = ARTIFACT_DIR,
    device: str | None = None,
):
    torch = _require_torch()
    path = artifact_paths(split, artifact_dir)["head"]
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    head = build_head(
        input_dim=int(checkpoint.get("input_dim", INPUT_DIM)),
        hidden_dim=int(checkpoint.get("hidden_dim", HIDDEN_DIM)),
        dropout=float(checkpoint.get("dropout", DROPOUT)),
    )
    head.load_state_dict(checkpoint["state_dict"])
    head.eval()
    if device and device != "cpu":
        head = head.to(device)
    return head, checkpoint


def _mean_pool(hidden, attention_mask, special_tokens_mask):
    torch = _require_torch()
    mask = attention_mask.to(hidden.dtype) * (1.0 - special_tokens_mask.to(hidden.dtype))
    lengths = mask.sum(dim=1).clamp(min=1.0)
    pooled = (hidden * mask.unsqueeze(-1)).sum(dim=1) / lengths.unsqueeze(-1)
    if not torch.isfinite(pooled).all():
        raise RuntimeError("Non-finite pooled embedding.")
    return pooled


class FusionV1Encoder:
    """Frozen ChemBERTa + ESM-2 encoders with the training-time pooling rule."""

    def __init__(self, device: str | None = None):
        torch = _require_torch()
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self._compound_tokenizer = None
        self._compound_model = None
        self._protein_tokenizer = None
        self._protein_model = None

    def _load_compound(self):
        if self._compound_model is None:
            from transformers import AutoModel, AutoTokenizer

            self._compound_tokenizer = AutoTokenizer.from_pretrained(CHEMBERTA_NAME)
            self._compound_model = (
                AutoModel.from_pretrained(CHEMBERTA_NAME).to(self.device).eval()
            )

    def _load_protein(self):
        if self._protein_model is None:
            from transformers import AutoModel, AutoTokenizer

            self._protein_tokenizer = AutoTokenizer.from_pretrained(ESM2_NAME)
            self._protein_model = (
                AutoModel.from_pretrained(ESM2_NAME).to(self.device).eval()
            )

    def encode_compounds(
        self,
        smiles: Sequence[str],
        batch_size: int = 32,
        verbose: bool = False,
    ) -> np.ndarray:
        torch = _require_torch()
        cleaned = [canonicalize_smiles(item) for item in smiles]
        output = np.zeros((len(cleaned), COMPOUND_DIM), dtype=np.float32)
        if not cleaned:
            return output
        self._load_compound()
        iterator = range(0, len(cleaned), batch_size)
        if verbose:
            from tqdm.auto import tqdm

            iterator = tqdm(iterator, desc="ChemBERTa compounds", unit="batch")
        for start in iterator:
            batch = cleaned[start : start + batch_size]
            encoded = self._compound_tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=MAX_COMPOUND_TOKENS,
                return_tensors="pt",
                return_special_tokens_mask=True,
            )
            special = encoded.pop("special_tokens_mask").to(self.device)
            encoded = {key: value.to(self.device) for key, value in encoded.items()}
            with torch.inference_mode():
                hidden = self._compound_model(**encoded).last_hidden_state
            pooled = _mean_pool(hidden, encoded["attention_mask"], special)
            output[start : start + len(batch)] = pooled.detach().cpu().numpy()
        return output

    def encode_proteins(
        self,
        sequences: Sequence[str],
        batch_size: int = 4,
        verbose: bool = False,
    ) -> np.ndarray:
        torch = _require_torch()
        cleaned = [validate_sequence(item) for item in sequences]
        output = np.zeros((len(cleaned), PROTEIN_DIM), dtype=np.float32)
        if not cleaned:
            return output
        self._load_protein()

        chunks: list[str] = []
        weights: list[int] = []
        owners: list[int] = []
        for index, sequence in enumerate(cleaned):
            for start in range(0, len(sequence), PROTEIN_CHUNK_RESIDUES):
                chunk = sequence[start : start + PROTEIN_CHUNK_RESIDUES]
                chunks.append(chunk)
                weights.append(len(chunk))
                owners.append(index)
        if not chunks:
            return output

        chunk_vectors = np.zeros((len(chunks), PROTEIN_DIM), dtype=np.float32)
        iterator = range(0, len(chunks), batch_size)
        if verbose:
            from tqdm.auto import tqdm

            iterator = tqdm(iterator, desc="ESM-2 proteins", unit="batch")
        for start in iterator:
            batch = chunks[start : start + batch_size]
            encoded = self._protein_tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=PROTEIN_CHUNK_RESIDUES + 2,
                return_tensors="pt",
                return_special_tokens_mask=True,
            )
            special = encoded.pop("special_tokens_mask").to(self.device)
            encoded = {key: value.to(self.device) for key, value in encoded.items()}
            with torch.inference_mode():
                hidden = self._protein_model(**encoded).last_hidden_state
            pooled = _mean_pool(hidden, encoded["attention_mask"], special)
            chunk_vectors[start : start + len(batch)] = pooled.detach().cpu().numpy()

        accum = np.zeros((len(cleaned), PROTEIN_DIM), dtype=np.float64)
        weights_sum = np.zeros(len(cleaned), dtype=np.float64)
        for index, vector in enumerate(chunk_vectors):
            owner = owners[index]
            weight = weights[index]
            accum[owner] += vector.astype(np.float64) * weight
            weights_sum[owner] += weight
        if np.any(weights_sum == 0):
            raise RuntimeError("At least one protein produced no embedding chunks.")
        return (accum / weights_sum[:, None]).astype(np.float32)


def _softmax(logits: np.ndarray) -> np.ndarray:
    values = np.asarray(logits, dtype=np.float64).reshape(-1)
    values = values - values.max()
    exponent = np.exp(values)
    return exponent / exponent.sum()


def _set_label(included: Sequence[bool], labels: Sequence[str] = LABELS) -> str:
    selected = [label for label, keep in zip(labels, included) if keep]
    if not selected:
        return "EMPTY"
    return "|".join(selected)


def _aps_scores(probabilities: np.ndarray, u: float = 0.5) -> np.ndarray:
    """Adaptive prediction-set scores for a binary probability vector."""
    other = 1.0 - probabilities
    return np.where(probabilities >= other, u * probabilities, other + u * probabilities)


def select_calibration(calibration: dict, year: int | float | None = None) -> dict:
    """Resolve a year-specific walk-forward calibration when one is present.

    Without a ``walkforward`` block this returns the input unchanged. For a
    walk-forward artifact, ``year=None`` uses the latest saved schedule, a
    pre-2020 year falls back to the fixed calibration, and later years use the
    latest saved year.
    """
    schedule = calibration.get("walkforward")
    if not isinstance(schedule, dict):
        return calibration
    years = schedule.get("years")
    if not isinstance(years, dict) or not years:
        return calibration

    effective_year = None
    entry = None
    if year is None:
        entry = schedule.get("latest")
        effective_year = schedule.get("latest_year")
    else:
        target = int(year)
        entry = years.get(str(target))
        if entry is None:
            known = sorted(int(y) for y in years)
            if target < known[0]:
                return calibration
            entry = schedule.get("latest")
            effective_year = schedule.get("latest_year")
        else:
            effective_year = target
    if not isinstance(entry, dict):
        return calibration

    resolved = dict(calibration)
    resolved.update(
        {
            "temperature": float(entry.get("temperature", calibration.get("temperature", 1.0))),
            "marginal": {"quantile": float(entry["marginal_quantile"])},
            "mondrian": {"quantiles": list(entry["mondrian_quantiles"])},
            "score": str(schedule.get("score", "aps")),
            "aps_u": float(schedule.get("aps_u", 0.5)),
            "calibration_policy": str(schedule.get("policy", "walkforward_aps_mondrian")),
            "calibration_year": effective_year,
        }
    )
    return resolved


def conformal_sets(
    probabilities: Sequence[float], calibration: dict, year: int | float | None = None
) -> dict:
    """Return marginal and class-conditional sets from saved calibration quantiles.

    ``year`` selects a walk-forward calibration when the calibration JSON
    contains a ``walkforward`` schedule. Older artifacts without that block keep
    the original one-minus-probability behaviour.
    """
    resolved = select_calibration(calibration, year)
    p = np.asarray(probabilities, dtype=float).reshape(-1)
    if p.shape != (2,) or not np.isfinite(p).all():
        raise ValueError("probabilities must be a finite length-2 vector")
    marginal_q = float(resolved["marginal"]["quantile"])
    class_q = resolved["mondrian"]["quantiles"]
    if isinstance(class_q, dict):
        class_q = [class_q.get("0", class_q.get(0)), class_q.get("1", class_q.get(1))]
    class_q = np.asarray(class_q, dtype=float).reshape(-1)
    if class_q.shape != (2,) or not np.isfinite(class_q).all():
        raise ValueError("class-conditional quantiles must be a finite length-2 vector")
    score = str(resolved.get("score", "one_minus_p"))
    if score == "aps":
        scores = _aps_scores(p, float(resolved.get("aps_u", 0.5)))
        marginal_included = scores <= marginal_q + 1e-12
        class_included = scores <= class_q + 1e-12
    else:
        marginal_included = (1.0 - p) <= marginal_q + 1e-12
        class_included = (1.0 - p) <= class_q + 1e-12
    return {
        "marginal": _set_label(marginal_included),
        "class_conditional": _set_label(class_included),
        "marginal_included": marginal_included.tolist(),
        "class_conditional_included": class_included.tolist(),
        "marginal_quantile": marginal_q,
        "class_conditional_quantiles": class_q.tolist(),
        "conformal_score": score,
        "calibration_year": resolved.get("calibration_year"),
    }


class FusionV1Scorer:
    """Score one compound-protein pair with a split-specific local model."""

    def __init__(
        self,
        split: str,
        artifact_dir: Path = ARTIFACT_DIR,
        device: str | None = None,
        encoder: FusionV1Encoder | None = None,
    ):
        if split not in SPLITS:
            raise ValueError(f"Unsupported split: {split}")
        status = artifact_status(artifact_dir)
        if not status.available:
            raise FileNotFoundError(
                "Fusion V1 reproduction artifacts are incomplete: "
                + ", ".join(status.missing)
            )
        self.split = split
        self.artifact_dir = artifact_dir
        self.manifest = load_manifest(artifact_dir) or {}
        self.calibration = load_calibration(split, artifact_dir)
        self.scaler = joblib.load(artifact_paths(split, artifact_dir)["scaler"])
        self.head, self.checkpoint = load_head(split, artifact_dir, device=device)
        self.encoder = encoder or FusionV1Encoder(device=device)
        self.temperature = float(self.calibration.get("temperature", 1.0))
        self.device = device

    def score(self, smiles: str, sequence: str, year: int | float | None = None) -> dict:
        cleaned_smiles = canonicalize_smiles(smiles)
        cleaned_sequence = validate_sequence(sequence)
        compound = self.encoder.encode_compounds([cleaned_smiles])
        protein = self.encoder.encode_proteins([cleaned_sequence])
        features = np.concatenate([compound[0], protein[0]]).reshape(1, -1)
        scaled = self.scaler.transform(features).astype(np.float32)

        calibration = select_calibration(self.calibration, year)
        temperature = float(calibration.get("temperature", self.temperature))
        torch = _require_torch()
        with torch.inference_mode():
            tensor = torch.from_numpy(scaled)
            if self.device and self.device != "cpu":
                tensor = tensor.to(self.device)
            logits = self.head(tensor).detach().cpu().numpy()[0]
        probabilities = _softmax(logits / max(temperature, 1e-6))
        predicted_index = int(np.argmax(probabilities))
        sets = conformal_sets(probabilities, calibration)
        return {
            "split": self.split,
            "model_id": self.manifest.get("model_id", "fusion-v1-reproduction"),
            "smiles": cleaned_smiles,
            "sequence_length": len(cleaned_sequence),
            "p_inactive": float(probabilities[0]),
            "p_active": float(probabilities[1]),
            "predicted_label": LABELS[predicted_index],
            "temperature": temperature,
            "calibration_policy": calibration.get("calibration_policy"),
            "calibration_year": calibration.get("calibration_year"),
            **sets,
        }
