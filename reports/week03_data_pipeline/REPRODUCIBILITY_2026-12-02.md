# Cross-machine reproducibility check: ChEMBL 37, Network 1 and Open Targets Network 2

**Date:** 2026-12-02  
**Repository base commit:** `c226c81`
**Scope:** ChEMBL 37 extraction, compound standardization and Network 1 rebuild; full five-script Open Targets 26.09 Network 2 rebuild. BindingDB was not rebuilt.

## Claim

Both data paths were rebuilt on different hardware, a different Windows installation and a fresh Python environment. Every expected Network 1 checkpoint matched the committed manifest. The Open Targets target index and mapping bridge were identical to the pre-rebuild copies after LF normalization, and the rebuilt Network 2 tables reproduced the expected row counts and passed 17/17 critical checks.

The earlier Week 3 rerun was same-machine; this run adds an independent cross-machine reproduction.

## Environment

| Component | Value |
|---|---|
| OS | Windows 11 Pro, version 10.0.26200, build 26200 |
| CPU / RAM | AMD Ryzen 7 5700 / 31.8 GiB |
| GPU | NVIDIA GeForce RTX 3060, 12.0 GiB |
| Python | 3.12.6 |
| Environment manager | uv 0.13.10 |
| PyTorch | 2.14.1+cu130, CUDA available |
| Test command | `python -m pytest -q` |

## Source verification

### ChEMBL 37

- URL: `https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_37/chembl_37_sqlite.tar.gz`
- Archive size: `5,764,252,857` bytes
- SHA-256: `33c203740555f96067710cdfc1c3c55d890660e5908ec5cbf5817492c290d281`
- Publisher checksum: matched EBI `checksums.txt`
- Extracted database: `30,480,314,368` bytes
- Database release row: `ChEMBL_37`, dated `2026-05-01`
- `COUNT(*) FROM activities`: `24,527,044`

### Open Targets 26.09

- Target: `https://ftp.ebi.ac.uk/pub/databases/opentargets/platform/26.09/output/target/`
- Source-specific associations: `https://ftp.ebi.ac.uk/pub/databases/opentargets/platform/26.09/output/association_by_datasource_direct/`
- Overall-direct associations: `https://ftp.ebi.ac.uk/pub/databases/opentargets/platform/26.09/output/association_overall_direct/`
- Disease metadata: `https://ftp.ebi.ac.uk/pub/databases/opentargets/platform/26.09/output/disease/`
- Downloaded: 3 target shards (~20.6 MB), 14 source-specific shards (~821 MB), 14 overall-direct shards (~799 MB), 1 disease shard (~6.05 MB).
- Publisher checksum: not published for these files. Per-shard SHA-256 values were recorded in `outputs/week09_network2/network2_download_manifest.csv` and `outputs/week10/network2_overall_direct_audit.json`.

## Commands run

### Network 1

```powershell
python -m src.ingest.chembl_extract
python -m src.network.standardize_compounds
python -m src.network.build_network1
python -m src.network.validate_network1
python -m pytest -q
```

### Network 2

```powershell
.\.venv\Scripts\python.exe scripts\week09\validate_opentargets_targets.py
.\.venv\Scripts\python.exe scripts\week09\prepare_network2_association_inputs.py
.\.venv\Scripts\python.exe scripts\week09\build_network2_direct_associations.py
.\.venv\Scripts\python.exe scripts\week10\build_network2_overall_direct.py
.\.venv\Scripts\python.exe scripts\week10\validate_network2.py
```

## Checkpoints

### Network 1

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
| Fast test suite | 94 passed, 1 deselected | 94 passed, 1 deselected | pass |

Additional matching values: `50,339` multi-fragment compounds, `478,250` non-empty scaffolds, `333,583` scaffold groups and `18,078` high-disagreement pairs.

### Network 2

| Checkpoint | Reproduced | Expected | Result |
|---|---:|---:|---|
| Open Targets target index | 78,733 | 78,733 | match |
| Input UniProt accessions | 2,312 | 2,312 | match |
| Accessions with an Open Targets target | 2,301 | 2,301 | match |
| High-confidence bridge | 2,295 | 2,295 | match |
| Source-specific direct rows | 1,739,224 | 1,739,224 | match |
| Overall-direct rows | 1,633,220 | 1,633,220 | match |
| Targets / diseases in edges | 2,295 / 21,268 | 2,295 / 21,268 | match |
| Network 2 validation | 17/17 | 17/17 | pass |
| Network 2 tests | 12 passed | 12 passed | pass |
| Full fast suite | 94 passed, 1 deselected | 94 passed, 1 deselected | pass |

Additional matching values: `2,303` accessions with Ensembl mapping, `131` one-to-many mappings requiring review, `9` without Ensembl mapping, `2` without an Open Targets target, `17` bridge accessions requiring review, and `1` non-protein-coding bridge target.

## Artifact fingerprints

| Artifact | Rows / lines | Bytes | SHA-256 |
|---|---:|---:|---|
| `opentargets_target_index.csv` | 78,734 lines | 4,455,587 | `ee62d94263c6e6d4a2d9d375e462fa0312d714e37b406ee328f12d8b0682a014` (LF-normalized) |
| `uniprot_opentargets_target_bridge.csv` | 2,552 lines | 373,724 | `7e6f11614b705674251c3d2b89fa66329095d85cc22da0ba43fd9812db2ec528` (LF-normalized) |
| `uniprot_opentargets_primary_bridge.csv` | 2,296 lines | 415,001 | `f0dbe4bec3acd1b0e0836aa7db0a354d7299417ce03d6f5987174fcb1df1d46f` (LF-normalized) |
| `network2_direct_associations.parquet` | 1,739,224 | 247,958,155 | `95a6a05c55a74320e1e9f00a10ba97a9dde4cf6acdbd899036fc1a102de6d35d` |
| `network2_overall_direct.parquet` | 1,633,220 | 343,744,306 | `ae5b59781b8bbf79570007eced4bd8c60405c49b80019068d7059bf7f0c32cfb` |

## Build notes

- The target validator originally kept a PyArrow reader open while renaming the downloaded Parquet file. Windows raised `WinError 32`; the reader is now closed before the atomic replace.
- Open Targets overall-direct rows can contain null-like `aggregationValue` values while the source field is non-nullable. The builder now normalizes empty/`"None"`/`"null"`/`"<null>"` values to null and marks the curated field nullable before writing.
- Both fixes change execution safety only. Rebuilt row counts, cardinalities and validation results match the expected Network 2 checkpoints.

## Outcome

**PASS.** The ChEMBL 37 → Network 1 path reproduced every expected checkpoint. The full Open Targets 26.09 → Network 2 path reproduced the expected target index, bridge, source-specific rows, overall-direct rows, disease coverage and 17/17 validation checks. Regenerated CSV bridge/target files were identical to the pre-rebuild copies after LF normalization. The versioned ChEMBL 37 URL is recorded in `data/MANIFEST.md` and `reports/week03_data_pipeline/references.md`.
