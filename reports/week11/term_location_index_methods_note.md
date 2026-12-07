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
- Gene terms: blinded-sheet gene symbol + UniProt gene names/synonyms + UniProt protein/alternative names + a small transparent manual alias list (e.g. 5-HT2B, hERG, KOR).
- Matching: case-insensitive boundary-aware regex over section text; counted per section.
- Section source: Europe PMC full-text JATS XML when available (`jats_xml_tags` / `jats_xml_body_only`), else Europe PMC abstract JSON (`europepmc_json:*`), else sheet title/abstract only.
- Co-occurrence: list of sections where both a drug term and a gene term have >=1 hit. Empty list means no co-occurring section was found by this mechanical pass (not a label).

## Outputs
- CSV: `reports/week11/term_location_index.csv` (sha256 `77514d60c81e805d9c85832d344a4e46b623379ac91e1855fa25a3ca62e7c178`)
- JSON: `reports/week11/term_location_index.json` (sha256 `693f9a450151db362e13d843d733666ea71af7241d7ca5984549940a22346167`)
- Manifest: `reports/week11/term_location_index_manifest.json`
- Cached full texts/abstract JSON: `outputs/week11/retrieval_runs/20261202T064516Z/fulltext_cache/` (82 files)

## Counts
- Rows: 48
- Source modes: {"full_text_xml": 32, "abstract_json_only": 15, "sheet_title_abstract_only": 1}
- Section parse confidence: {"high_xml_sections": 32, "abstract_only_no_fulltext_sections": 15, "sheet_title_abstract_only_no_fetch": 1}

## Same-work flag
User requested a same-work flag for rows 12 and 16. The index records this as a manual flag on data rows 12 and 16 (sheet rows 13 and 17) with their record IDs/titles unchanged; it does not merge or relabel records.
