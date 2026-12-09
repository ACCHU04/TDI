from __future__ import annotations

"""Local one-row-at-a-time annotation helper for Week 11.

The tool displays the blinded sheet row, highlights drug/gene terms, and shows
mechanical term locations from reports/week11/term_location_index.json.
It does NOT suggest labels.  Labels are written to a NEW file:
    outputs/week11/retrieval_runs/<run>/retrieval_annotation_tool_<annotator>.csv

Usage:
    python scripts/week11/annotate_week11.py --annotator OWNER
    python scripts/week11/annotate_week11.py --annotator ABHISHEK

Then open http://127.0.0.1:8765/
"""

import argparse
import csv
import html
import json
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.week11.build_term_location_index import (  # noqa: E402
    BLINDED_SHEET,
    OUT_JSON,
    PROJECT_ROOT as INDEX_PROJECT_ROOT,
    build_document,
    extract_sections_from_abstract_json,
    extract_sections_from_jats,
    norm_space,
    snippet_for_hit,
)

DIRECTION_LABELS = ["SUPPORT", "CONTRADICT", "UNKNOWN"]
CATEGORY_LABELS = ["MECHANISTIC", "DISEASE_CONTEXT", "COUNTER", "SAFETY", "OTHER"]
FULL_TEXT_LABELS = ["YES", "NO"]

LABEL_COLUMNS = [
    "pair_id",
    "candidate_id",
    "drug_name",
    "gene_symbol",
    "disease_name",
    "record_id",
    "title",
    "abstract",
    "publication_year",
    "journal",
    "source_url",
    "full_text_accessible",
    "full_text_access_note",
    "evidence_category",
    "direction_label",
    "annotation_rationale",
    "annotator",
    "annotation_status",
]
LABEL_FIELDS = [
    "full_text_accessible",
    "full_text_access_note",
    "evidence_category",
    "direction_label",
    "annotation_rationale",
]
SECTION_LABELS = {
    "title": "Title",
    "abstract": "Abstract",
    "introduction_background": "Introduction / Background",
    "methods": "Methods / Materials",
    "results_figures_tables": "Results / Figures / Tables",
    "discussion": "Discussion / Conclusion",
    "references": "References",
    "other_unparsed": "Other / Unparsed",
}


def strip_tags(text: str) -> str:
    return norm_space(re.sub(r"<[^>]+>", " ", text or ""))


def load_sheet(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for index, row in enumerate(rows, start=2):
        row["_sheet_row"] = str(index)
        row["_data_row"] = str(index - 1)
        row["pair_id"] = row.get("pair_id") or f"{row.get('candidate_id','')}::{row.get('record_id','')}"
    return rows


def is_complete(label: dict[str, str]) -> bool:
    return (
        (label.get("direction_label") or "").strip().upper() in DIRECTION_LABELS
        and (label.get("evidence_category") or "").strip().upper() in CATEGORY_LABELS
        and (label.get("full_text_accessible") or "").strip().upper() in FULL_TEXT_LABELS
        and bool((label.get("annotation_rationale") or "").strip())
    )


class AnnotationTool:
    def __init__(self, annotator: str, sheet: Path, index_json: Path, output: Path) -> None:
        self.annotator = annotator.strip().upper()
        self.sheet = sheet
        self.output = output
        self.rows = load_sheet(sheet)
        if not self.rows:
            raise SystemExit(f"No rows in {sheet}")
        self.index = json.loads(index_json.read_text(encoding="utf-8"))
        self.index_by_pair = {row["pair_id"]: row for row in self.index.get("rows", [])}
        self.lock = threading.Lock()
        self.labels = self._load_or_init_labels()

    def _metadata_for(self, row: dict[str, str]) -> dict[str, str]:
        return {column: row.get(column, "") for column in LABEL_COLUMNS if column not in LABEL_FIELDS}

    def _load_or_init_labels(self) -> list[dict[str, str]]:
        by_pair: dict[str, dict[str, str]] = {}
        if self.output.exists():
            with self.output.open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    pair_id = (row.get("pair_id") or "").strip()
                    if pair_id:
                        by_pair[pair_id] = {column: row.get(column, "") for column in LABEL_COLUMNS}
        labels: list[dict[str, str]] = []
        for row in self.rows:
            pair_id = row["pair_id"]
            label = by_pair.get(pair_id)
            if label is None:
                label = {column: "" for column in LABEL_COLUMNS}
                label.update(self._metadata_for(row))
                label["annotator"] = self.annotator
                label["annotation_status"] = "PENDING"
            else:
                for column, value in self._metadata_for(row).items():
                    if not (label.get(column) or "").strip():
                        label[column] = value
                if not (label.get("annotator") or "").strip():
                    label["annotator"] = self.annotator
                if not (label.get("annotation_status") or "").strip():
                    label["annotation_status"] = "PENDING"
            for field in LABEL_FIELDS:
                label[field] = (label.get(field) or "").strip()
            labels.append(label)
        return labels

    def _document_for(self, row: dict[str, str], index_row: dict) -> tuple[str, list[dict[str, str]]]:
        sections: list[dict] = []
        fetch = index_row.get("fetch") or {}
        xml = fetch.get("xml") or {}
        xml_path = xml.get("path")
        if xml_path:
            path = INDEX_PROJECT_ROOT / xml_path
            if path.exists():
                try:
                    sections, _ = extract_sections_from_jats(path.read_bytes())
                except Exception:
                    sections = []
        if not sections:
            metadata = fetch.get("metadata") or {}
            metadata_path = metadata.get("path")
            if metadata_path:
                path = INDEX_PROJECT_ROOT / metadata_path
                if path.exists():
                    try:
                        sections, _ = extract_sections_from_abstract_json(path.read_bytes())
                    except Exception:
                        sections = []
        if not sections:
            title = strip_tags(row.get("title", ""))
            abstract = strip_tags(row.get("abstract", ""))
            if title:
                sections.append({
                    "section": "title",
                    "text": title,
                    "determination": "sheet_csv:title",
                    "section_id": "title",
                    "section_title": "",
                    "section_path": ["Title"],
                    "section_display": "Title",
                })
            if abstract:
                sections.append({
                    "section": "abstract",
                    "text": abstract,
                    "determination": "sheet_csv:abstract",
                    "section_id": "abstract",
                    "section_title": "",
                    "section_path": ["Abstract"],
                    "section_display": "Abstract",
                })
        doc_text, sections = build_document(sections)
        out: list[dict[str, str]] = []
        for section in sections:
            name = section.get("section", "other_unparsed")
            text = section.get("text", "")
            if not text:
                continue
            out.append({
                "section": name,
                "label": SECTION_LABELS.get(name, name),
                "display": section.get("section_display") or section.get("section_title") or SECTION_LABELS.get(name, name),
                "text": text,
                "determination": section.get("determination", ""),
                "section_title": section.get("section_title", ""),
                "section_id": section.get("section_id", ""),
                "section_path": section.get("section_path", []),
                "char_start": section.get("char_start"),
                "char_end": section.get("char_end"),
            })
        return doc_text, out

    def _snippets(self, index_row: dict, doc_text: str) -> list[dict]:
        out: list[dict] = []
        for kind, key in (("drug", "drug_hits"), ("gene", "gene_hits")):
            for hit in index_row.get(key, []) or []:
                try:
                    start = int(hit["start"])
                    end = int(hit["end"])
                except Exception:
                    continue
                snippet = snippet_for_hit(doc_text, {**hit, "start": start, "end": end})
                out.append({
                    "kind": kind,
                    "term": hit.get("term", ""),
                    "source": hit.get("source", ""),
                    "start": start,
                    "end": end,
                    "hit_index": hit.get("hit_index"),
                    "section": hit.get("section", ""),
                    "section_id": hit.get("section_id", ""),
                    "section_title": hit.get("section_title", ""),
                    "section_path": hit.get("section_path", []),
                    "section_display": hit.get("section_display", ""),
                    **snippet,
                })
        out.sort(key=lambda hit: (hit["start"], hit["end"], hit.get("term", "").lower()))
        for i, hit in enumerate(out, 1):
            hit["document_order_index"] = i
        return out

    def row_payload(self, idx: int) -> dict:
        row = self.rows[idx]
        index_row = self.index_by_pair.get(row["pair_id"], {})
        label = self.labels[idx]
        doc_text, sections = self._document_for(row, index_row)
        return {
            "idx": idx,
            "total": len(self.rows),
            "pair_id": row["pair_id"],
            "candidate_id": row.get("candidate_id", ""),
            "drug_name": row.get("drug_name", ""),
            "gene_symbol": row.get("gene_symbol", ""),
            "disease_name": row.get("disease_name", ""),
            "record_id": row.get("record_id", ""),
            "publication_year": row.get("publication_year", ""),
            "journal": row.get("journal", ""),
            "source_url": row.get("source_url", ""),
            "title": strip_tags(row.get("title", "")),
            "abstract": strip_tags(row.get("abstract", "")),
            "sections": sections,
            "snippets": self._snippets(index_row, doc_text),
            "index": {
                "source_mode": index_row.get("source_mode", ""),
                "section_parse_confidence": index_row.get("section_parse_confidence", ""),
                "document_char_length": index_row.get("document_char_length"),
                "drug_total_hits": index_row.get("drug_total_hits", 0),
                "drug_sections_with_hits": index_row.get("drug_sections_with_hits", []),
                "drug_subsections_with_hits": index_row.get("drug_subsections_with_hits", []),
                "drug_matched_terms": index_row.get("drug_matched_terms", []),
                "gene_total_hits": index_row.get("gene_total_hits", 0),
                "gene_sections_with_hits": index_row.get("gene_sections_with_hits", []),
                "gene_subsections_with_hits": index_row.get("gene_subsections_with_hits", []),
                "gene_matched_terms": index_row.get("gene_matched_terms", []),
                "same_subsection_cooccurrence": index_row.get("same_subsection_cooccurrence", []),
                "same_subsection_cooccurrence_count": index_row.get("same_subsection_cooccurrence_count", 0),
                "nearest_drug_gene_char_distance": index_row.get("nearest_drug_gene_char_distance"),
                "nearest_drug_gene_pair": index_row.get("nearest_drug_gene_pair"),
                "nearest_drug_gene_distance_basis": index_row.get("nearest_drug_gene_distance_basis", ""),
                "hit_snippet_radius_chars": index_row.get("hit_snippet_radius_chars"),
                "drug_terms_searched": index_row.get("drug_terms_searched", []),
                "gene_terms_searched": index_row.get("gene_terms_searched", []),
                "same_work_manual_flag": index_row.get("same_work_manual_flag", ""),
                "fulltext_xml_cached_path": ((index_row.get("fetch") or {}).get("xml") or {}).get("path", ""),
            },
            "labels": {field: label.get(field, "") for field in LABEL_FIELDS},
            "annotator": self.annotator,
        }

    def meta(self) -> dict:
        completed = sum(1 for label in self.labels if is_complete(label))
        incomplete = [i for i, label in enumerate(self.labels) if not is_complete(label)]
        return {
            "annotator": self.annotator,
            "total": len(self.labels),
            "completed": completed,
            "incomplete_indices": incomplete,
            "output": str(self.output),
        }

    def save(self, idx: int, payload: dict) -> dict:
        if idx < 0 or idx >= len(self.labels):
            raise ValueError("row index out of range")
        with self.lock:
            label = self.labels[idx]
            for field in LABEL_FIELDS:
                label[field] = str(payload.get(field, "") or "").strip()
            label["direction_label"] = label["direction_label"].upper()
            label["evidence_category"] = label["evidence_category"].upper()
            label["full_text_accessible"] = label["full_text_accessible"].upper()
            label["annotator"] = self.annotator
            label["annotation_status"] = "COMPLETE" if is_complete(label) else "PENDING"
            self._write_csv()
            return {
                "saved": True,
                "complete": is_complete(label),
                "status": label["annotation_status"],
                "meta": self.meta(),
            }

    def _write_csv(self) -> None:
        self.output.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.output.with_suffix(self.output.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=LABEL_COLUMNS)
            writer.writeheader()
            for label in self.labels:
                writer.writerow({column: label.get(column, "") for column in LABEL_COLUMNS})
        tmp.replace(self.output)


class Handler(BaseHTTPRequestHandler):
    tool: AnnotationTool

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            page = HTML_PAGE.replace("__ANNOTATOR__", html.escape(self.tool.annotator))
            page = page.replace("__OUTPUT__", html.escape(str(self.tool.output)))
            self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
            return
        if parsed.path == "/api/meta":
            self._json(200, self.tool.meta())
            return
        if parsed.path == "/api/row":
            query = parse_qs(parsed.query)
            try:
                idx = int(query.get("idx", ["0"])[0])
            except ValueError:
                self._json(400, {"error": "idx must be an integer"})
                return
            if idx < 0 or idx >= len(self.tool.rows):
                self._json(404, {"error": "row index out of range"})
                return
            self._json(200, self.tool.row_payload(idx))
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/save":
            self._json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            idx = int(payload.get("idx"))
            result = self.tool.save(idx, payload)
            self._json(200, result)
        except Exception as exc:  # noqa: BLE001
            self._json(400, {"error": f"{type(exc).__name__}: {exc}"})

    def log_message(self, fmt: str, *args: object) -> None:
        pass


HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Week 11 annotation — __ANNOTATOR__</title>
<style>
:root{
  --bg:#0f1115; --panel:#171a21; --panel2:#1e232d; --text:#e8ebf0; --muted:#9aa4b2;
  --line:#2b3240; --accent:#7dd3fc; --drug:#fbbf24; --gene:#34d399; --danger:#fb7185;
}
*{box-sizing:border-box}
body{margin:0;font-family:ui-sans-serif,system-ui,Segoe UI,Roboto,Arial,sans-serif;background:var(--bg);color:var(--text);line-height:1.45}
header{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:12px 18px;border-bottom:1px solid var(--line);background:#0c0e12;position:sticky;top:0;z-index:10}
.brand{font-weight:700;letter-spacing:.2px}
.badge{font-size:11px;font-weight:600;color:#0b1220;background:var(--accent);padding:2px 7px;border-radius:999px;margin-left:8px}
.progress{font-size:13px;color:var(--muted)}
.banner{padding:8px 18px;background:#172033;border-bottom:1px solid var(--line);font-size:13px;color:#cbd5e1}
main{display:grid;grid-template-columns:360px minmax(0,1fr);gap:0;min-height:calc(100vh - 90px)}
aside{border-right:1px solid var(--line);background:var(--panel);padding:16px;overflow:auto;max-height:calc(100vh - 90px);position:sticky;top:58px}
#document{padding:22px 28px;overflow:auto}
h1{font-size:22px;line-height:1.25;margin:0 0 8px}
h2{font-size:14px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:22px 0 8px}
h3{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:18px 0 8px}
.meta{font-size:13px;color:var(--muted);margin-bottom:10px}
.pill{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:2px 8px;margin:2px 4px 2px 0;font-size:12px;color:#cbd5e1}
.drug{color:var(--drug)} .gene{color:var(--gene)}
mark.drug{background:rgba(251,191,36,.22);color:#fde68a;border-radius:3px;padding:0 1px}
mark.gene{background:rgba(52,211,153,.18);color:#a7f3d0;border-radius:3px;padding:0 1px}
button{font:inherit;font-size:13px;color:var(--text);background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;cursor:pointer}
button:hover{border-color:#475569}
button.active{border-color:var(--accent);background:#0b2a3a;color:#e0f2fe}
button.primary{background:var(--accent);color:#08121c;border-color:var(--accent);font-weight:700}
button:disabled{opacity:.45;cursor:not-allowed}
.row-buttons{display:flex;flex-wrap:wrap;gap:6px}
.row-buttons button{flex:1 1 auto}
textarea{width:100%;min-height:84px;resize:vertical;background:#0d1117;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px;font:inherit;font-size:13px}
input{background:#0d1117;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:7px;font:inherit;font-size:13px;width:100%}
.actions{display:flex;gap:8px;margin-top:12px}
.actions button{flex:1}
.status{font-size:12px;color:var(--muted);min-height:18px;margin-top:8px}
#sections .section{border-top:1px solid var(--line);padding:10px 0 16px}
#sections .text{white-space:pre-wrap;font-size:14.5px}
#sections .section.refs .text{color:#93a0b4;font-size:13px}
#snippets .hit{border-top:1px solid var(--line);padding:10px 0 12px}
#snippets .hit:first-child{border-top:0}
#snippets .hitmeta{font-size:12px;color:var(--muted);margin-bottom:5px}
#snippets .hitmeta b{color:var(--text)}
#snippets .snippet{white-space:pre-wrap;overflow-wrap:anywhere;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12.5px;background:#0d1117;border:1px solid var(--line);border-radius:8px;padding:8px;color:#d6deea}
.nearest{color:var(--accent)}
details{border-top:1px solid var(--line);margin-top:16px;padding-top:12px}
summary{cursor:pointer;color:#cbd5e1;font-size:13px}
.small{font-size:12px;color:var(--muted)}
.kbd{display:inline-block;border:1px solid var(--line);border-bottom-width:2px;border-radius:4px;padding:0 5px;font-size:11px;color:#cbd5e1}
footer{position:fixed;bottom:0;left:0;right:0;background:#0c0e12;border-top:1px solid var(--line);padding:6px 14px;font-size:12px;color:var(--muted);z-index:20}
a{color:var(--accent)}
@media (max-width:900px){main{grid-template-columns:1fr}aside{position:static;max-height:none;border-right:0;border-bottom:1px solid var(--line)}footer{position:static}}
</style>
</head>
<body>
<header>
  <div class="brand">Week 11 annotation <span class="badge">mechanical location aid</span></div>
  <div class="progress" id="progress">loading…</div>
</header>
<div class="banner">
  This tool shows <b>where</b> drug/gene terms appear. It does not tell you what they mean. Labels are yours.
  The label file is <span class="small">__OUTPUT__</span>.
</div>
<main>
  <aside>
    <div class="meta" id="pairMeta"></div>
    <div id="termPills"></div>
    <section>
      <h3>Full text</h3>
      <div><a id="sourceLink" target="_blank" rel="noreferrer">Open source</a></div>
      <div class="small" id="cachePath"></div>
      <div class="row-buttons" id="fulltextButtons" style="margin-top:8px">
        <button data-kind="full_text_accessible" data-value="YES">Y — accessible</button>
        <button data-kind="full_text_accessible" data-value="NO">N — not accessible</button>
      </div>
      <textarea id="fullTextNote" placeholder="Full-text access note (optional)"></textarea>
    </section>
    <section>
      <h3>Direction</h3>
      <div class="row-buttons" id="directionButtons"></div>
    </section>
    <section>
      <h3>Evidence category</h3>
      <div class="row-buttons" id="categoryButtons"></div>
    </section>
    <section>
      <h3>Rationale</h3>
      <textarea id="rationale" placeholder="Required to mark complete"></textarea>
    </section>
    <div class="actions">
      <button class="primary" id="saveBtn">Save</button>
      <button id="nextIncompleteBtn">Next incomplete</button>
    </div>
    <div class="status" id="saveStatus"></div>
    <details>
      <summary>Term location summary (mechanical)</summary>
      <div class="small" id="termSummary"></div>
    </details>
  </aside>
  <section id="document">
    <div class="meta" id="docMeta"></div>
    <h1 id="docTitle"></h1>
    <h2>All hit snippets (document order, raw)</h2>
    <div class="meta" id="snippetMeta"></div>
    <div id="snippets"></div>
    <h2>Full text</h2>
    <div id="sections"></div>
  </section>
</main>
<footer>
  Shortcuts: <span class="kbd">1</span>/<span class="kbd">2</span>/<span class="kbd">3</span> direction ·
  <span class="kbd">4</span>–<span class="kbd">8</span> category ·
  <span class="kbd">Y</span>/<span class="kbd">N</span> full text ·
  <span class="kbd">Ctrl</span>+<span class="kbd">Enter</span> save &amp; next ·
  <span class="kbd">←</span>/<span class="kbd">→</span> navigate
</footer>
<script>
const DIRECTIONS = [["SUPPORT","1"],["CONTRADICT","2"],["UNKNOWN","3"]];
const CATEGORIES = [["MECHANISTIC","4"],["DISEASE_CONTEXT","5"],["COUNTER","6"],["SAFETY","7"],["OTHER","8"]];
const SECTION_LABELS = {
  title:"Title", abstract:"Abstract", introduction_background:"Introduction / Background",
  methods:"Methods / Materials", results_figures_tables:"Results / Figures / Tables",
  discussion:"Discussion / Conclusion", references:"References", other_unparsed:"Other / Unparsed"
};
let state = {idx:0,total:0,row:null,meta:null,dirty:false};

const $ = (id) => document.getElementById(id);
const escapeRegExp = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const escapeHtml = (s) => s.replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

function highlight(text, drugTerms, geneTerms){
  const escaped = escapeHtml(text || "");
  const map = new Map();
  (drugTerms || []).forEach(t => { if (t && t.trim()) map.set(t.trim().toLowerCase(), "drug"); });
  (geneTerms || []).forEach(t => { if (t && t.trim()) map.set(t.trim().toLowerCase(), "gene"); });
  const terms = [...map.keys()].filter(t => t.length >= 2).sort((a,b) => b.length - a.length);
  if (!terms.length) return escaped;
  const re = new RegExp("(?<![A-Za-z0-9])(" + terms.map(escapeRegExp).join("|") + ")(?![A-Za-z0-9])", "gi");
  return escaped.replace(re, (m) => `<mark class="${map.get(m.toLowerCase()) || "term"}">${m}</mark>`);
}

function setStatus(text){ $("saveStatus").textContent = text || ""; }

async function loadMeta(){
  const res = await fetch("/api/meta");
  state.meta = await res.json();
  $("progress").textContent = `${state.meta.completed}/${state.meta.total} complete · ${state.meta.annotator}`;
}

function isComplete(labels){
  return ["SUPPORT","CONTRADICT","UNKNOWN"].includes((labels.direction_label||"").toUpperCase())
    && ["MECHANISTIC","DISEASE_CONTEXT","COUNTER","SAFETY","OTHER"].includes((labels.evidence_category||"").toUpperCase())
    && ["YES","NO"].includes((labels.full_text_accessible||"").toUpperCase())
    && (labels.annotation_rationale||"").trim().length > 0;
}

function labelButtons(containerId, values, active){
  const container = $(containerId);
  container.innerHTML = "";
  values.forEach(([value, key]) => {
    const b = document.createElement("button");
    b.textContent = `${value} (${key})`;
    b.dataset.kind = containerId === "directionButtons" ? "direction_label" : "evidence_category";
    b.dataset.value = value;
    if ((active||"").toUpperCase() === value) b.classList.add("active");
    b.addEventListener("click", () => setLabel(b.dataset.kind, value));
    container.appendChild(b);
  });
}

function setLabel(kind, value){
  if (!state.row) return;
  state.row.labels[kind] = value;
  state.dirty = true;
  renderLabelButtons();
  renderFulltextButtons();
}

function renderLabelButtons(){
  const labels = state.row.labels;
  labelButtons("directionButtons", DIRECTIONS, labels.direction_label);
  labelButtons("categoryButtons", CATEGORIES, labels.evidence_category);
}

function renderFulltextButtons(){
  const value = (state.row.labels.full_text_accessible || "").toUpperCase();
  document.querySelectorAll("#fulltextButtons button").forEach(b => {
    b.classList.toggle("active", b.dataset.value === value);
  });
}

function renderTermPills(){
  const row = state.row;
  $("termPills").innerHTML = "";
  const add = (text, cls) => {
    const span = document.createElement("span");
    span.className = "pill " + (cls||"");
    span.textContent = text;
    $("termPills").appendChild(span);
  };
  add(row.drug_name, "drug");
  add(row.gene_symbol, "gene");
  if (row.disease_name) add(row.disease_name);
}

function renderTermSummary(){
  const ix = state.row.index || {};
  const list = (v) => Array.isArray(v) && v.length ? v.join(", ") : "[]";
  const subs = (v) => Array.isArray(v) && v.length
    ? v.map(s => `${s.section_display || s.section_id || "unknown"} (${s.hit_count_total ?? 0})`).join(" | ")
    : "[]";
  const co = (v) => Array.isArray(v) && v.length
    ? v.map(s => typeof s === "string" ? s : (s.section_display || s.section_id || "unknown")).join(" | ")
    : "[]";
  const nearest = ix.nearest_drug_gene_pair;
  const nearestText = nearest
    ? `drug "${nearest.drug_term}" (${nearest.drug_section_display}) to gene "${nearest.gene_term}" (${nearest.gene_section_display}); ${nearest.order}`
    : "no drug/gene hit pair";
  $("termSummary").innerHTML = `
    <div><b>source:</b> ${escapeHtml(ix.source_mode || "")} | <b>parse:</b> ${escapeHtml(ix.section_parse_confidence || "")}</div>
    <div><b>drug hits:</b> ${ix.drug_total_hits ?? 0} | sections: ${escapeHtml(list(ix.drug_sections_with_hits))}</div>
    <div><b>drug subsections:</b> ${escapeHtml(subs(ix.drug_subsections_with_hits))}</div>
    <div><b>gene hits:</b> ${ix.gene_total_hits ?? 0} | sections: ${escapeHtml(list(ix.gene_sections_with_hits))}</div>
    <div><b>gene subsections:</b> ${escapeHtml(subs(ix.gene_subsections_with_hits))}</div>
    <div><b>same-subsection co-occurrence:</b> ${escapeHtml(co(ix.same_subsection_cooccurrence))}</div>
    <div><b>nearest drug-gene distance:</b> <span class="nearest">${ix.nearest_drug_gene_char_distance ?? "null"} chars</span> | ${escapeHtml(nearestText)}</div>
    <div><b>distance basis:</b> ${escapeHtml(ix.nearest_drug_gene_distance_basis || "")}</div>
    <div><b>drug terms searched:</b> ${escapeHtml((ix.drug_terms_searched||[]).join(" | "))}</div>
    <div><b>gene terms searched:</b> ${escapeHtml((ix.gene_terms_searched||[]).join(" | "))}</div>
    ${ix.same_work_manual_flag ? `<div><b>manual flag:</b> ${escapeHtml(ix.same_work_manual_flag)}</div>` : ""}
  `;
}

function renderSnippets(){
  const row = state.row;
  const container = $("snippets");
  const snippets = row.snippets || [];
  const docLen = row.index?.document_char_length;
  const radius = row.index?.hit_snippet_radius_chars ?? 200;
  const nearest = row.index?.nearest_drug_gene_pair;
  const nearestText = nearest
    ? `Nearest drug/gene gap: ${row.index?.nearest_drug_gene_char_distance ?? "null"} chars (drug "${nearest.drug_term}" to gene "${nearest.gene_term}").`
    : "Nearest drug/gene gap: null (one side has no hits).";
  $("snippetMeta").textContent = `${snippets.length} hits in document order; ${radius} characters either side; unfiltered and unranked. ${nearestText}`;
  if (!snippets.length) {
    container.innerHTML = `<div class="small">No drug/gene hits in the cached text for this row.</div>`;
    return;
  }
  container.innerHTML = snippets.map(hit => {
    const cls = hit.kind === "gene" ? "gene" : "drug";
    const before = (hit.snippet_start ?? 0) > 0 ? "\u2026" : "";
    const after = docLen != null && (hit.snippet_end ?? 0) < docLen ? "\u2026" : "";
    return `<div class="hit">
      <div class="hitmeta"><span class="pill ${cls}">${escapeHtml(hit.kind)}</span> <b>${escapeHtml(hit.term || "")}</b>
        <span class="small">source: ${escapeHtml(hit.source || "")} | chars ${hit.start}-${hit.end} | ${escapeHtml(hit.section_display || hit.section || "unknown")}</span></div>
      <div class="snippet">${before}${escapeHtml(hit.snippet || "")}${after}</div>
    </div>`;
  }).join("");
}

function renderSections(){
  const row = state.row;
  const container = $("sections");
  container.innerHTML = "";
  const drugTerms = row.index?.drug_terms_searched || [];
  const geneTerms = row.index?.gene_terms_searched || [];
  (row.sections || []).forEach(sec => {
    const wrap = document.createElement("div");
    wrap.className = "section" + (sec.section === "references" ? " refs" : "");
    const h = document.createElement("h2");
    const base = SECTION_LABELS[sec.section] || sec.section;
    h.textContent = sec.display || (sec.section_title ? `${base} \u2014 ${sec.section_title}` : base);
    const text = document.createElement("div");
    text.className = "text";
    text.innerHTML = highlight(sec.text, drugTerms, geneTerms);
    wrap.appendChild(h);
    wrap.appendChild(text);
    container.appendChild(wrap);
  });
  if (!row.sections || row.sections.length === 0) {
    container.innerHTML = `<div class="section"><div class="text">No text could be loaded for this row.</div></div>`;
  }
}

function render(){
  const row = state.row;
  $("progress").textContent = `${state.meta.completed}/${state.meta.total} complete · ${state.meta.annotator}`;
  $("pairMeta").innerHTML = `
    <div><b>Row ${row.idx + 1}/${row.total}</b> · ${escapeHtml(row.record_id)}</div>
    <div>${escapeHtml(row.drug_name)} → <span class="gene">${escapeHtml(row.gene_symbol)}</span> · ${escapeHtml(row.disease_name)}</div>
    <div class="small">${escapeHtml(row.publication_year || "")} ${escapeHtml(row.journal || "")}</div>
  `;
  $("docMeta").textContent = `${row.record_id} · ${row.publication_year || ""} ${row.journal || ""} \u2014 nearest drug-gene gap: ${row.index?.nearest_drug_gene_char_distance ?? "null"} chars`;
  $("docTitle").textContent = row.title || "(no title)";
  $("sourceLink").href = row.source_url || "#";
  $("cachePath").textContent = row.index?.fulltext_xml_cached_path ? "cached: " + row.index.fulltext_xml_cached_path : "no cached full-text XML (abstract/title only)";
  $("fullTextNote").value = row.labels.full_text_access_note || "";
  $("rationale").value = row.labels.annotation_rationale || "";
  renderTermPills();
  renderLabelButtons();
  renderFulltextButtons();
  renderTermSummary();
  renderSnippets();
  renderSections();
  setStatus(isComplete(row.labels) ? "Complete" : "Incomplete");
}

async function loadRow(idx, force){
  if (!force && state.dirty && !confirm("Discard unsaved changes?")) return;
  const res = await fetch(`/api/row?idx=${idx}`);
  if (!res.ok) { setStatus("Failed to load row"); return; }
  state.row = await res.json();
  state.idx = idx;
  state.dirty = false;
  render();
}

async function save(advance){
  if (!state.row) return;
  const payload = {
    idx: state.idx,
    full_text_accessible: state.row.labels.full_text_accessible || "",
    full_text_access_note: $("fullTextNote").value,
    evidence_category: state.row.labels.evidence_category || "",
    direction_label: state.row.labels.direction_label || "",
    annotation_rationale: $("rationale").value
  };
  const res = await fetch("/api/save", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
  const data = await res.json();
  if (!res.ok) { setStatus(data.error || "Save failed"); return; }
  state.row.labels.full_text_access_note = payload.full_text_access_note;
  state.row.labels.annotation_rationale = payload.annotation_rationale;
  state.dirty = false;
  state.meta = data.meta;
  $("progress").textContent = `${state.meta.completed}/${state.meta.total} complete · ${state.meta.annotator}`;
  setStatus(data.complete ? "Saved · complete" : "Saved · incomplete");
  if (advance) {
    const next = nextIndex();
    if (next !== null) await loadRow(next, true);
  }
}

function nextIndex(){
  if (!state.meta) return null;
  const incomplete = state.meta.incomplete_indices.filter(i => i > state.idx);
  if (incomplete.length) return incomplete[0];
  return state.idx < state.meta.total - 1 ? state.idx + 1 : null;
}

$("fulltextButtons").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-kind]");
  if (!b) return;
  setLabel(b.dataset.kind, b.dataset.value);
});
$("saveBtn").addEventListener("click", () => save(false));
$("nextIncompleteBtn").addEventListener("click", () => { const n = nextIndex(); if (n !== null) loadRow(n); });
$("fullTextNote").addEventListener("input", () => { state.dirty = true; });
$("rationale").addEventListener("input", () => { state.dirty = true; });

document.addEventListener("keydown", (e) => {
  if (!state.row) return;
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  const typing = tag === "TEXTAREA" || tag === "INPUT";
  if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); save(true); return; }
  if (typing) return;
  if (e.key === "ArrowLeft") { if (state.idx > 0) loadRow(state.idx - 1); return; }
  if (e.key === "ArrowRight") { if (state.idx < state.total - 1) loadRow(state.idx + 1); return; }
  const dir = {"1":"SUPPORT","2":"CONTRADICT","3":"UNKNOWN"}[e.key];
  if (dir) { setLabel("direction_label", dir); return; }
  const cat = {"4":"MECHANISTIC","5":"DISEASE_CONTEXT","6":"COUNTER","7":"SAFETY","8":"OTHER"}[e.key];
  if (cat) { setLabel("evidence_category", cat); return; }
  if (e.key.toLowerCase() === "y") { setLabel("full_text_accessible", "YES"); return; }
  if (e.key.toLowerCase() === "n") { setLabel("full_text_accessible", "NO"); return; }
  if (e.key.toLowerCase() === "s") { save(false); }
});

(async function init(){
  await loadMeta();
  const first = state.meta.incomplete_indices.length ? state.meta.incomplete_indices[0] : 0;
  await loadRow(first, true);
})();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--annotator", default="OWNER", help="OWNER or ABHISHEK")
    parser.add_argument("--sheet", type=Path, default=BLINDED_SHEET)
    parser.add_argument("--index-json", type=Path, default=OUT_JSON)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if args.output is None:
        run_dir = args.sheet.parent
        args.output = run_dir / f"retrieval_annotation_tool_{args.annotator.strip().lower()}.csv"

    tool = AnnotationTool(args.annotator, args.sheet, args.index_json, args.output)
    Handler.tool = tool
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}/"
    print(f"Annotation tool: {url}")
    print(f"Annotator: {tool.annotator}")
    print(f"Rows: {len(tool.rows)}")
    print(f"Output: {tool.output}")
    if not args.no_browser:
        threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
