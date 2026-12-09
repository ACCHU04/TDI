# Week 11 term-location index (mechanical)

This artifact reports **where** drug and gene terms appear in fetched publication text for the 48 blinded Week 11 annotation rows.
It does **not** report labels, does **not** interpret evidence, and must not be used as an annotation decision.

## Inputs (blinded / allowed)
- Blinded sheet: `outputs/week11/retrieval_runs/20261202T064516Z/retrieval_annotation_sheet.csv` (sha256 `6b0c0d9e1d64a05297db95d69248b2c6fb27e900a4febcddf598430874177612`)
- Candidate drug search terms: `data/processed/week10_candidates.csv` (sha256 `ee8f13bed61683b3c44d4f0e4416a59745de845be12eb9f668ffb5ff475c2c27`)
- Gene aliases (UniProt + transparent manual common aliases): `reports/week11/term_location_uniprot_aliases.json` (sha256 `34a97064ea9100909a9b5c2dd3c41ca9adcd9a2d5e13f8a280763d498ea40a05`)

## Not used
- `retrieval_strategy_key.csv` (not read)
- `retrieval_strategy_manifest.csv` (not read)
- `retrieval_records.jsonl` (not read)

## Method
- Drug terms: blinded-sheet drug name + Week 10 candidate search terms + mechanical name variants.
- Gene terms: blinded-sheet gene symbol + UniProt gene names/synonyms + UniProt protein/alternative names + a small transparent manual alias list (e.g. 5-HT2B, hERG, KOR). The manual additions are stored under `manual_common_aliases` in `reports/week11/term_location_uniprot_aliases.json` (for example ACVRL1 `ALK-1`; ADRA1A alpha-1A names); they are a documented convenience list, not UniProt synonyms.
- Matching: case-insensitive boundary-aware regex over normalized document text; every hit is retained with its character offsets and source subsection.
- Section source: Europe PMC full-text JATS XML when available (`jats_xml_tags` / `jats_xml_body_only`), else Europe PMC abstract JSON (`europepmc_json:*`), else sheet title/abstract only.
- Document offsets: section texts are joined in document order with two newlines; offsets refer to that normalized document string.
- Subsection co-occurrence: list of subsections where both a drug term and a gene term have >=1 hit. Empty list means no co-occurring subsection was found by this mechanical pass (not a label).
- Distance: `nearest_drug_gene_char_distance` is the gap between the nearest drug and gene hit edges; `0` means overlapping spans and `null` means one side has no hits.
- Snippets: the committed index stores offsets only. The local annotation tool generates 200 characters either side of every hit, in document order, without filtering or ranking; raw snippets are not stored in this artifact.

## Outputs
- CSV: `reports/week11/term_location_index.csv` (sha256 `49469b716f7846d15904ffb5fcb53df831877fe9d0ca3cef3c50efd9a22420a0`)
- JSON: `reports/week11/term_location_index.json` (sha256 `c2d9614ee501280ec827ff87b6774629242a643723560a39a2596be3f41fb187`)
- Manifest: `reports/week11/term_location_index_manifest.json`
- Cached full texts/abstract JSON: `outputs/week11/retrieval_runs/20261202T064516Z/fulltext_cache/` (88 files)

## Counts
- Rows: 48
- Source modes: {"full_text_xml": 37, "abstract_json_only": 11}
- Section parse confidence: {"high_xml_sections": 37, "abstract_only_no_fulltext_sections": 11}

## Same-work flag
User requested a same-work flag for rows 12 and 16. The index records this as a manual flag on data rows 12 and 16 (sheet rows 13 and 17) with their record IDs/titles unchanged; it does not merge or relabel records.
