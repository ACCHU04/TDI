# Week 11 execution utilities

The run_week11_pipeline.py script coordinates the final local run without duplicating Week 10 processing code.

## Prepare the pilot

```powershell
python scripts/week11/run_week11_pipeline.py --phase prepare
```

Defaults: seed 42, 3 candidates per state, maximum 9 candidates, 5 documents per candidate per strategy. It runs pytest, the joint Network 2 validator, candidate generation, four-arm Europe PMC retrieval and blinded annotation-sheet preparation. It stops at the first failed gate.

## Build the mechanical term-location index

The index is a shared, label-free location aid built from the blinded sheet only. It must not be built from the strategy key or retrieval records.

```powershell
# Fetch missing metadata/XML, then rebuild
python scripts/week11/build_term_location_index.py

# Offline rebuild from the existing cache
python scripts/week11/build_term_location_index.py --cache-only
```

Outputs live under `reports/week11/`: `term_location_index.csv`, `term_location_index.json`, `term_location_index_manifest.json`, `term_location_index_methods_note.md` and `term_location_uniprot_aliases.json`. The manifest holds the input/output SHA-256 hashes, source-mode counts and the rows 12/16 same-work flag. Coverage is explicit: `full_text_xml` or `abstract_json_only`; abstract-only rows do not have a reliable full-text section parse.

The index reports the actual subsection path (for example `Methods — Heroin Self-Administration Behavior.`), every hit offset in normalized document text, same-subsection co-occurrence, and the character gap between the nearest drug hit and nearest gene hit. It stores hit offsets only; it does not store raw snippets. Snippets are generated locally by the tool from the cached text.

## Annotate with the local tool

Start one annotator at a time:

```powershell
python scripts/week11/annotate_week11.py --annotator OWNER
python scripts/week11/annotate_week11.py --annotator ABHISHEK
```

The tool opens at `http://127.0.0.1:8765`. It highlights drug/gene terms, shows subsection-level mechanical locations, nearest drug-gene character distance, parse confidence, and every hit snippet in document order (about 200 characters either side, unfiltered and unranked). It records direction, evidence category, full-text availability and rationale. It never pre-fills labels and never edits `retrieval_annotation_owner.csv` or `retrieval_annotation_abhishek.csv`; it writes a new `retrieval_annotation_tool_<annotator>.csv` by default. Keyboard: `1/2/3` direction, `4-8` category, `Y/N` full text, `Ctrl+Enter` save and next, `left/right` navigate.

Useful options: `--sheet`, `--index-json`, `--output`, `--host`, `--port` and `--no-browser`. The accepted label values come from `compute_annotation_agreement.py`; rationale is required for a complete annotation.

## Evaluate after manual annotation

Complete the frozen owner and Abhishek files with valid `direction_label`, `evidence_category`, `full_text_accessible` and `annotation_rationale` values, then run:

```powershell
python scripts/week11/run_week11_pipeline.py --phase evaluate
```

This phase refuses to run when any annotation is incomplete or invalid.

## Inspect status

```powershell
python scripts/week11/run_week11_pipeline.py --phase status
```

The runner writes its local status to outputs/week11/week11_execution_status.json. It must not be committed with raw/processed data, retrieval abstracts or private strategy files.
