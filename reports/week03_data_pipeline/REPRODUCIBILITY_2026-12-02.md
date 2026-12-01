# Cross-machine reproducibility check: ChEMBL 37 to Network 1

**Date:** 2026-12-02  
**Repository commit:** `c226c81`  
**Scope:** ChEMBL 37 extraction, compound standardization and Network 1 rebuild. BindingDB was not rebuilt.

## Claim

The ChEMBL-only data path was rebuilt on different hardware, a different Windows installation and a fresh Python environment. Every expected checkpoint matched the committed manifest. The earlier Week 3 rerun was same-machine; this run adds an independent cross-machine reproduction.

## Environment

| Component | Value |
|---|---|
| OS | Windows 11 Pro, version 10.0.26200, build 26200 |
| CPU / RAM | AMD Ryzen 7 5700 / 31.8 GiB |
| GPU | NVIDIA GeForce RTX 3060, 12.0 GiB |
| Python | 3.12.6 |
| Environment manager | uv 0.13.10 |
| PyTorch | 2.14.1+cu130, CUDA available |
| Test command | `python -m pytest -q -rs` |

## Source verification

- URL: `https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_37/chembl_37_sqlite.tar.gz`
- Archive size: `5,764,252,857` bytes
- SHA-256: `33c203740555f96067710cdfc1c3c55d890660e5908ec5cbf5817492c290d281`
- Publisher checksum: matched EBI `checksums.txt`
- Extracted database: `30,480,314,368` bytes
- Database release row: `ChEMBL_37`, dated `2026-05-01`
- `COUNT(*) FROM activities`: `24,527,044`

## Commands run

```powershell
python -m src.ingest.chembl_extract
python -m src.network.standardize_compounds
python -m src.network.build_network1
python -m src.network.validate_network1
python -m pytest -q -rs
```

## Checkpoints

| Checkpoint | Reproduced | Expected | Result |
|---|---:|---:|---|
| Targets | 5,869 | 5,869 | match |
| Activity rows | 8,299,186 | 8,299,186 | match |
| Compounds in standardization | 1,559,417 | 1,559,417 | match |
| Standardized OK | 1,557,250 | 1,557,250 | match |
| Network 1 rows | 1,905,586 | 1,905,586 | match |
| ACTIVE / INACTIVE | 748,430 / 1,157,156 | 748,430 / 1,157,156 | match |
| Compounds / proteins | 1,006,840 / 2,312 | 1,006,840 / 2,312 | match |
| Leakage check | passed | passed | match |
| Network 1 validation | 13/13 | 13/13 | pass |
| Fast test suite | 94 passed, 0 skipped, 1 deselected | 94 passed, 1 deselected | pass |

Additional matching values: `50,339` multi-fragment compounds, `478,250` non-empty scaffolds, `333,583` scaffold groups and `18,078` high-disagreement pairs.

## Outcome

**PASS.** No substantive content differences were found in the regenerated tracked result files; Git reported only Windows line-ending metadata on the working copy. The versioned ChEMBL 37 URL is now recorded in `data/MANIFEST.md` and `reports/week03_data_pipeline/references.md`.
