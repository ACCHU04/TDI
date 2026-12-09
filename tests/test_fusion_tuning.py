from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import StandardScaler

from scripts.analysis import tune_fusion_v1_head as tune
from src.model import fusion_v1 as fv
from src.model import train_fusion_v1_reproduction as tfv


def _frame() -> pd.DataFrame:
    rows = []
    for idx in range(40):
        rows.append(
            {
                "accession": f"p{idx // 5}",
                "scaffold_group": f"s{idx // 4}",
                "year": 2019 if idx < 20 else 2018,
                "label": "ACTIVE" if idx % 2 else "INACTIVE",
                "label_int": 1 if idx % 2 else 0,
            }
        )
    return pd.DataFrame(rows)


def test_targetcold_validation_has_no_protein_overlap():
    frame = _frame()
    labels = frame["label_int"].to_numpy()
    train_pos, val_pos, meta = tfv.make_validation_split(
        "targetcold", frame, labels, 42
    )

    train_proteins = set(frame.iloc[train_pos]["accession"])
    val_proteins = set(frame.iloc[val_pos]["accession"])
    assert meta["strategy"] == "targetcold"
    assert meta["group_overlap"] == 0
    assert train_proteins.isdisjoint(val_proteins)
    assert len(train_pos) + len(val_pos) == len(frame)


def test_temporal_validation_uses_later_year_only():
    frame = _frame()
    labels = frame["label_int"].to_numpy()
    train_pos, val_pos, meta = tfv.make_validation_split(
        "temporal", frame, labels, 42, temporal_val_year=2019
    )

    assert set(frame.iloc[train_pos]["year"]) == {2018}
    assert set(frame.iloc[val_pos]["year"]) == {2019}
    assert meta["val_year"] == 2019
    assert meta["train_rows"] == 20
    assert meta["val_rows"] == 20


def test_attach_pair_metadata_merges_once(tmp_path: Path, monkeypatch):
    pairs = pd.DataFrame(
        {
            "pik": ["k1", "k2"],
            "accession": ["a", "b"],
            "label": ["ACTIVE", "INACTIVE"],
            "label_int": [1, 0],
            "split": ["random", "random"],
            "partition": ["train", "train"],
        }
    )
    network = pd.DataFrame(
        {
            "pik": ["k1", "k2"],
            "accession": ["a", "b"],
            "scaffold_group": ["s1", "s2"],
            "year": [2019, 2018],
        }
    )
    path = tmp_path / "network.parquet"
    network.to_parquet(path, index=False)
    monkeypatch.setattr(tfv, "NETWORK1", path)

    out = tfv.attach_pair_metadata(pairs)

    assert len(out) == len(pairs)
    assert out["scaffold_group"].tolist() == ["s1", "s2"]
    assert out["year"].tolist() == [2019, 2018]


def test_validated_trainer_refits_on_full_train():
    torch = pytest.importorskip("torch")
    frame = _frame()
    labels = frame["label_int"].to_numpy(dtype=np.int64)
    c_idx = np.arange(len(frame), dtype=np.int64) % 4
    p_idx = np.arange(len(frame), dtype=np.int64) % 3
    compound = torch.randn(4, 384)
    protein = torch.randn(3, 320)
    features = np.concatenate(
        [compound.numpy()[c_idx], protein.numpy()[p_idx]], axis=1
    ).astype(np.float32)
    scaler = StandardScaler().fit(features)
    train_pos, val_pos, meta = tfv.make_validation_split(
        "targetcold", frame, labels, 42
    )

    model, training = tfv.train_head_indexed_validated(
        c_idx,
        p_idx,
        labels,
        compound,
        protein,
        scaler,
        42,
        torch.device("cpu"),
        train_pos=train_pos,
        val_pos=val_pos,
        validation_metadata=meta,
        hidden_dim=8,
        dropout=0.1,
        epochs=1,
        patience=1,
        batch_size=8,
        refit_full_train=True,
    )

    assert training["refit_full_train"] is True
    assert training["refit_epochs"] >= 1
    assert training["validation"]["group_overlap"] == 0
    assert model(torch.zeros(2, 704)).shape == (2, 2)


def test_every_run_output_is_saved_and_resumable(tmp_path: Path):
    torch = pytest.importorskip("torch")
    output_dir = tmp_path / "tuning"
    stage = "screen"
    split = "temporal"
    config_value = {"hidden_dim": 8, "dropout": 0.1, "lr": 1e-3, "weight_decay": 1e-4}
    config_key = tune._config_key(config_value)
    run_dir = tune._run_dir(output_dir, stage, split, config_key, 42)
    model = fv.build_head(input_dim=704, hidden_dim=8, dropout=0.1)
    scaler = StandardScaler()
    result = {
        "split": split,
        "stage": stage,
        "seed": 42,
        "config": config_value,
        "config_key": config_key,
        "run_dir": str(run_dir),
        "validation": {"strategy": "temporal"},
        "val_metrics": {"roc_auc": 0.5},
    }
    predictions = {
        "row_positions": np.arange(4),
        "logits": np.zeros((4, 2), dtype=np.float32),
        "probabilities": np.full((4, 2), 0.5, dtype=np.float32),
        "labels": np.array([0, 1, 0, 1]),
    }

    tune.save_run_outputs(
        run_dir=run_dir,
        split=split,
        stage=stage,
        seed=42,
        config_value=config_value,
        model=model,
        scaler=scaler,
        result=result,
        predictions=predictions,
    )

    for name in ("fusion_head.pt", "scaler.joblib", "result.json", "predictions.npz"):
        assert (run_dir / name).exists()
    report_path = output_dir / "tuning_runs.json"
    report_path.write_text(json.dumps([result]), encoding="utf-8")

    loaded = tune.load_resume_runs(report_path, output_dir)

    assert len(loaded) == 1
    assert loaded[0]["run_dir"] == str(run_dir)
    assert torch.load(run_dir / "fusion_head.pt", map_location="cpu", weights_only=True)[
        "hidden_dim"
    ] == 8
