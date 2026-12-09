
from __future__ import annotations

"""Build a mechanical term-location index for the Week 11 blinded annotation sheet.

This tool reports WHERE drug/gene terms appear. It does NOT report what that means.
No labels, no verdicts, no strategy files.
"""

import argparse
import bisect
import csv
import hashlib
import json
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RUN_DIR = PROJECT_ROOT / "outputs/week11/retrieval_runs/20261202T064516Z"
BLINDED_SHEET = RUN_DIR / "retrieval_annotation_sheet.csv"
CANDIDATES_CSV = PROJECT_ROOT / "data/processed/week10_candidates.csv"
ALIASES_JSON = PROJECT_ROOT / "reports/week11/term_location_uniprot_aliases.json"
CACHE_DIR = RUN_DIR / "fulltext_cache"
OUT_CSV = PROJECT_ROOT / "reports/week11/term_location_index.csv"
OUT_JSON = PROJECT_ROOT / "reports/week11/term_location_index.json"
OUT_MANIFEST = PROJECT_ROOT / "reports/week11/term_location_index_manifest.json"
OUT_METHODS_NOTE = PROJECT_ROOT / "reports/week11/term_location_index_methods_note.md"

SECTION_ORDER = ["title", "abstract", "introduction_background", "methods", "results_figures_tables", "discussion", "references", "other_unparsed"]
USER_AGENT = "trustdti-term-index/1.0 (mechanical location index; no labels)"
SNIPPET_RADIUS_CHARS = 200


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def relpath(p: Path | str) -> str:
    return str(Path(p).resolve().relative_to(PROJECT_ROOT)).replace("\\", "/")


def norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def build_document(sections: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Join normalized sections in document order and record character spans.

    The offsets are in this normalized document string, not in the original XML.
    Sections are separated by two newlines; the separators are part of the
    document length but not part of any section span.
    """
    chunks: list[str] = []
    out: list[dict[str, Any]] = []
    pos = 0
    for section in sections:
        text = norm_space(section.get("text", ""))
        if not text:
            continue
        if chunks:
            pos += 2
        start = pos
        chunks.append(text)
        pos += len(text)
        item = dict(section)
        item["text"] = text
        item["char_start"] = start
        item["char_end"] = pos
        out.append(item)
    return "\n\n".join(chunks), out


def snippet_for_hit(doc_text: str, hit: dict[str, Any], radius: int = SNIPPET_RADIUS_CHARS) -> dict[str, Any]:
    start = max(0, int(hit["start"]) - radius)
    end = min(len(doc_text), int(hit["end"]) + radius)
    return {
        "snippet": doc_text[start:end],
        "snippet_start": start,
        "snippet_end": end,
        "snippet_radius_chars": radius,
    }


def load_blinded_rows() -> list[dict[str, str]]:
    with BLINDED_SHEET.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, start=2):
        r["_sheet_row"] = str(i)
        r["_data_row"] = str(i - 1)
        r["pair_id"] = r.get("pair_id") or f"{r.get('candidate_id','')}::{r.get('record_id','')}"
    return rows


def load_candidate_terms() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    if not CANDIDATES_CSV.exists():
        return out
    with CANDIDATES_CSV.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            cid = (r.get("candidate_id") or "").strip()
            if not cid:
                continue
            raw = (r.get("search_terms") or "").strip()
            terms: list[str] = []
            if raw:
                if raw.startswith("["):
                    try:
                        parsed = json.loads(raw)
                        if isinstance(parsed, list):
                            terms = [str(t).strip() for t in parsed if str(t).strip()]
                    except Exception:
                        terms = []
                if not terms:
                    terms = [t.strip() for t in raw.split(";") if t.strip()]
            out[cid] = {
                "drug_name": (r.get("drug_name") or "").strip(),
                "search_terms": terms,
                "chembl_id": (r.get("chembl_id") or "").strip(),
            }
    return out


def load_gene_aliases() -> dict[str, dict[str, Any]]:
    if not ALIASES_JSON.exists():
        return {}
    return json.loads(ALIASES_JSON.read_text(encoding="utf-8"))


def drug_terms_for(row: dict[str, str], candidates: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    cid = (row.get("candidate_id") or "").strip()
    name = (row.get("drug_name") or "").strip()
    terms: list[str] = []
    seen = set()

    def add(term: str, source: str) -> None:
        t = norm_space(term)
        if not t:
            return
        k = t.lower()
        if k in seen:
            return
        seen.add(k)
        terms.append({"term": t, "source": source})

    add(name, "blinded_sheet.drug_name")
    cand = candidates.get(cid, {})
    for t in cand.get("search_terms", []):
        add(t, "week10_candidates.search_terms")
    # Conservative mechanical variants from the name itself
    if name:
        add(name.replace("-", " "), "mechanical_name_variant")
        add(name.replace(" ", "-"), "mechanical_name_variant")
    # Deduped, preserve order
    return terms


def gene_terms_for(row: dict[str, str], aliases: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    sym = (row.get("gene_symbol") or "").strip()
    terms: list[str] = []
    seen = set()

    def add(term: str, source: str) -> None:
        t = norm_space(term)
        if not t:
            return
        k = t.lower()
        if k in seen:
            return
        seen.add(k)
        terms.append({"term": t, "source": source})

    add(sym, "blinded_sheet.gene_symbol")
    info = aliases.get(sym, {})
    for t in info.get("gene_names", []) or []:
        add(t, f"uniprot:{info.get('accession','')}.gene_names")
    pn = info.get("protein_name")
    if pn:
        add(pn, f"uniprot:{info.get('accession','')}.protein_name")
    for t in info.get("alt_protein_names", []) or []:
        add(t, f"uniprot:{info.get('accession','')}.alt_protein_names")
    for t in info.get("manual_common_aliases", []) or []:
        add(t, "manual_common_alias_transparent")
    return terms


def fetch_url(url: str, timeout: int = 25) -> tuple[int | None, bytes, str | None]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), None
    except urllib.error.HTTPError as e:
        body = b""
        try:
            body = e.read() or b""
        except Exception:
            pass
        return e.code, body, f"HTTPError:{e.code}"
    except Exception as e:
        return None, b"", f"{type(e).__name__}:{e}"


def record_key(record_id: str) -> str:
    return hashlib.sha1(record_id.encode("utf-8")).hexdigest()[:16]


def cache_path(record_id: str, suffix: str) -> Path:
    return CACHE_DIR / f"{record_key(record_id)}{suffix}"


def build_search_query(record_id: str) -> str:
    rid = (record_id or "").strip()
    if rid.upper().startswith("PMID:"):
        return f"EXT_ID:{rid[5:].strip()} AND SRC:MED"
    if rid.upper().startswith("PMCID:"):
        return f"PMCID:{rid[6:].strip()}"
    if rid.upper().startswith("DOI:"):
        return f'DOI:"{rid[4:].strip()}"'
    return f"EXT_ID:{rid}"


def meta_from_payload(body: bytes, record_id: str) -> dict[str, Any] | None:
    try:
        data = json.loads(body.decode("utf-8"))
        results = data.get("resultList", {}).get("result", []) or []
        result = results[0] if results else None
    except Exception:
        result = None
    if not result:
        return None
    return {
        "ok": True,
        "result": {k: result.get(k) for k in ["id","source","pmid","pmcid","doi","title","abstractText","inEPMC","isOpenAccess","hasPDF","hasTextMinedTerms","journalTitle","pubYear","authorString"]},
        "pmid": result.get("pmid"),
        "pmcid": result.get("pmcid"),
        "doi": result.get("doi"),
        "title": result.get("title"),
        "abstractText": result.get("abstractText"),
        "inEPMC": result.get("inEPMC"),
        "isOpenAccess": result.get("isOpenAccess"),
        "hasPDF": result.get("hasPDF"),
    }


def fetch_europe_pmc_metadata(record_id: str) -> dict[str, Any]:
    query = build_search_query(record_id)
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({
        "query": query,
        "format": "json",
        "resultType": "core",
        "pageSize": "5",
    })
    status, body, err = None, b"", None
    for attempt in range(3):
        status, body, err = fetch_url(url, timeout=30)
        if status == 200 and body:
            break
        time.sleep(1.5 * (attempt + 1))
    out: dict[str, Any] = {
        "url": url,
        "query": query,
        "status": status,
        "error": err,
        "bytes": len(body),
        "sha256": sha256_bytes(body) if body else None,
        "ok": False,
        "path": None,
    }
    p = cache_path(record_id, ".metadata.json")
    if status == 200 and body:
        p.write_bytes(body)
        out["path"] = str(p.relative_to(PROJECT_ROOT))
        parsed = meta_from_payload(body, record_id)
        if parsed:
            out.update(parsed)
        else:
            out["no_result"] = True
    return out


def fetch_europe_pmc_xml(record_id: str, pmcid: str) -> dict[str, Any]:
    pmcid = (pmcid or "").strip()
    if not pmcid:
        return {"url": None, "status": None, "error": "no_pmcid", "ok": False, "path": None, "bytes": 0, "sha256": None}
    if not pmcid.upper().startswith("PMC"):
        pmcid = "PMC" + pmcid
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/" + urllib.parse.quote(pmcid) + "/fullTextXML"
    status, body, err = None, b"", None
    for attempt in range(3):
        status, body, err = fetch_url(url, timeout=35)
        if status == 200 and body and len(body) > 200:
            break
        if status == 500:
            break
        time.sleep(1.5 * (attempt + 1))
    out: dict[str, Any] = {
        "url": url,
        "status": status,
        "error": err,
        "bytes": len(body),
        "sha256": sha256_bytes(body) if body else None,
        "ok": False,
        "path": None,
    }
    p = cache_path(record_id, ".fulltext.xml")
    if status == 200 and body and len(body) > 200:
        p.write_bytes(body)
        out["path"] = str(p.relative_to(PROJECT_ROOT))
        out["ok"] = True
    return out


def sections_from_meta(meta: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    title = norm_space(meta.get("title") or "")
    abstract = norm_space(meta.get("abstractText") or "")
    if title:
        sections.append({
            "section": "title",
            "text": title,
            "determination": "europepmc_json:title",
            "section_id": "title",
            "section_title": "",
            "section_path": ["Title"],
            "section_display": "Title",
        })
    if abstract:
        sections.append({
            "section": "abstract",
            "text": abstract,
            "determination": "europepmc_json:abstractText",
            "section_id": "abstract",
            "section_title": "",
            "section_path": ["Abstract"],
            "section_display": "Abstract",
        })
    return sections, {
        "section_determination_method": "europepmc_json_title_abstract",
        "pmcid": meta.get("pmcid"),
        "doi": meta.get("doi"),
        "inEPMC": meta.get("inEPMC"),
        "isOpenAccess": meta.get("isOpenAccess"),
    }


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1].lower()


def text_of(elem: ET.Element | None) -> str:
    if elem is None:
        return ""
    return norm_space(" ".join(elem.itertext()))


def classify_sec_title(title: str) -> str:
    t = (title or "").lower()
    tokens = set(re.findall(r"[a-z0-9]+", t))
    if not tokens:
        return "other_unparsed"
    if "references" in tokens or "reference" in tokens or "bibliography" in tokens:
        return "references"
    if "abstract" in tokens:
        return "abstract"
    if tokens & {"method", "methods", "materials", "experimental", "procedure", "procedures", "patients", "design", "statistics", "protocol", "protocols"}:
        return "methods"
    if tokens & {"result", "results", "findings", "outcome", "outcomes"}:
        return "results_figures_tables"
    if tokens & {"discussion", "conclusion", "conclusions"}:
        return "discussion"
    if tokens & {"introduction", "background"}:
        return "introduction_background"
    return "other_unparsed"


def _text_without_sections(elem: ET.Element | None) -> str:
    if elem is None:
        return ""
    parts: list[str] = []

    def walk(node: ET.Element) -> None:
        if local_name(node.tag) == "sec":
            return
        if node.text:
            parts.append(node.text)
        for child in node:
            walk(child)
            if child.tail:
                parts.append(child.tail)

    for child in elem:
        walk(child)
        if child.tail:
            parts.append(child.tail)
    return norm_space(" ".join(parts))


def _direct_child_text(sec: ET.Element, tag_name: str) -> str:
    for child in sec:
        if local_name(child.tag) == tag_name:
            return text_of(child)
    return ""


def extract_sections_from_jats(xml_bytes: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    meta: dict[str, Any] = {"section_determination_method": "none", "xml_parse_ok": False, "section_count": 0}
    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        meta["xml_parse_error"] = f"{type(e).__name__}:{e}"
        return sections, meta
    meta["xml_parse_ok"] = True

    article_title = None
    for el in root.iter():
        if local_name(el.tag) == "article-title" and article_title is None:
            article_title = text_of(el)
    if article_title:
        sections.append({
            "section": "title",
            "text": article_title,
            "determination": "jats_xml_tag:article-title",
            "section_id": "title",
            "section_title": "",
            "section_path": ["Title"],
            "section_display": "Title",
        })

    abs_count = 0
    for el in root.iter():
        if local_name(el.tag) == "abstract":
            abs_count += 1
            txt = text_of(el)
            if txt:
                section_id = f"abstract_{abs_count}"
                sections.append({
                    "section": "abstract",
                    "text": txt,
                    "determination": "jats_xml_tag:abstract",
                    "section_id": section_id,
                    "section_title": "",
                    "section_path": ["Abstract"],
                    "section_display": "Abstract",
                })

    body = None
    for el in root.iter():
        if local_name(el.tag) == "body":
            body = el
            break

    body_sections: list[dict[str, Any]] = []
    sec_count = 0

    def walk_node(node: ET.Element, parent_label: str, parent_titles: list[str]) -> None:
        nonlocal sec_count
        if local_name(node.tag) == "sec":
            sec_count += 1
            title = _direct_child_text(node, "title")
            label = classify_sec_title(title)
            if label == "other_unparsed":
                label = parent_label or "other_unparsed"
            path = parent_titles + ([title] if title else [f"Untitled section {sec_count}"])
            display = " \u2014 ".join(path) if path else title or label
            direct = _text_without_sections(node)
            if direct:
                body_sections.append({
                    "section": label,
                    "text": direct,
                    "determination": f"jats_xml_sec_title:{title}" if title else "jats_xml_sec_no_title",
                    "section_id": f"sec_{sec_count}",
                    "section_title": title or "",
                    "section_path": path,
                    "section_display": display,
                })
            for child in node:
                walk_node(child, label, path)
        else:
            for child in node:
                walk_node(child, parent_label, parent_titles)

    loose_parts: list[str] = []
    if body is not None:
        walk_node(body, "other_unparsed", [])
        for child in body:
            if local_name(child.tag) == "p":
                txt = text_of(child)
                if txt:
                    loose_parts.append(txt)

    if loose_parts:
        sections.append({
            "section": "other_unparsed",
            "text": "\n\n".join(loose_parts),
            "determination": "jats_xml_body_paragraphs_no_sec",
            "section_id": "body_loose",
            "section_title": "",
            "section_path": ["Other / Unparsed"],
            "section_display": "Other / Unparsed",
        })
    sections.extend(body_sections)

    ref_texts: list[str] = []
    for el in root.iter():
        if local_name(el.tag) in {"ref", "mixed-citation", "element-citation"}:
            txt = text_of(el)
            if txt:
                ref_texts.append(txt)
    if ref_texts:
        sections.append({
            "section": "references",
            "text": "\n".join(ref_texts[:500]),
            "determination": "jats_xml_tag:ref/mixed-citation/element-citation",
            "section_id": "references",
            "section_title": "",
            "section_path": ["References"],
            "section_display": "References",
        })

    meta["section_count"] = sec_count
    if sec_count > 0 or abs_count > 0 or article_title:
        meta["section_determination_method"] = "jats_xml_tags"
    elif body is not None:
        meta["section_determination_method"] = "jats_xml_body_only"
    return sections, meta


def extract_sections_from_abstract_json(json_bytes: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    meta = {"section_determination_method": "europepmc_abstract_json_only", "json_parse_ok": False}
    sections: list[dict[str, Any]] = []
    try:
        data = json.loads(json_bytes.decode("utf-8"))
    except Exception as e:
        meta["json_parse_error"] = f"{type(e).__name__}:{e}"
        return sections, meta
    meta["json_parse_ok"] = True
    result = None
    try:
        results = data.get("resultList", {}).get("result", [])
        if results:
            result = results[0]
    except Exception:
        result = None
    if not result:
        meta["no_result"] = True
        return sections, meta
    title = norm_space(result.get("title") or "")
    abstract = norm_space(result.get("abstractText") or "")
    if title:
        sections.append({
            "section": "title",
            "text": title,
            "determination": "europepmc_json:title",
            "section_id": "title",
            "section_title": "",
            "section_path": ["Title"],
            "section_display": "Title",
        })
    if abstract:
        sections.append({
            "section": "abstract",
            "text": abstract,
            "determination": "europepmc_json:abstractText",
            "section_id": "abstract",
            "section_title": "",
            "section_path": ["Abstract"],
            "section_display": "Abstract",
        })
    meta["pmcid"] = result.get("pmcid")
    meta["doi"] = result.get("doi")
    meta["isOpenAccess"] = result.get("isOpenAccess")
    meta["inEPMC"] = result.get("inEPMC")
    meta["hasFullTextXML"] = result.get("inEPMC")  # proxy; not definitive
    return sections, meta


def compile_patterns(terms: list[dict[str, str]]) -> list[dict[str, Any]]:
    pats = []
    for t in terms:
        term = t["term"]
        # boundary-aware; allow flexible whitespace
        pieces = [re.escape(p) for p in re.split(r"\s+", term.strip()) if p]
        if not pieces:
            continue
        body = r"\s+".join(pieces)
        # Use custom boundaries that work for hyphenated names like 5-HT2B
        pat = re.compile(r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9])", re.IGNORECASE)
        pats.append({"term": term, "source": t["source"], "pattern": pat})
    return pats


def find_hit_spans(text: str, patterns: list[dict[str, Any]], sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    starts = [int(s["char_start"]) for s in sections]
    hits: list[dict[str, Any]] = []
    for p in patterns:
        for m in p["pattern"].finditer(text or ""):
            idx = bisect.bisect_right(starts, m.start()) - 1
            if idx < 0:
                continue
            while idx + 1 < len(sections) and m.start() >= int(sections[idx]["char_end"]):
                idx += 1
            while idx > 0 and m.start() < int(sections[idx]["char_start"]):
                idx -= 1
            sec = sections[idx]
            sname = sec.get("section", "other_unparsed")
            if sname not in SECTION_ORDER:
                sname = "other_unparsed"
            display = sec.get("section_display") or sec.get("section_title") or sname
            hits.append({
                "term": p["term"],
                "source": p["source"],
                "start": m.start(),
                "end": m.end(),
                "section": sname,
                "section_id": sec.get("section_id") or sname,
                "section_title": sec.get("section_title", ""),
                "section_path": sec.get("section_path", []),
                "section_display": display,
                "determination": sec.get("determination"),
            })
    hits.sort(key=lambda h: (h["start"], h["end"], h["term"].lower()))
    for i, hit in enumerate(hits, 1):
        hit["hit_index"] = i
    return hits


def summarize_hits(hits: list[dict[str, Any]]) -> dict[str, Any]:
    by_section: dict[str, dict[str, Any]] = {s: {"hit_count_total": 0, "matched_terms": []} for s in SECTION_ORDER}
    section_terms: dict[str, dict[tuple[str, str], dict[str, Any]]] = {s: {} for s in SECTION_ORDER}
    subsection_data: dict[str, dict[str, Any]] = {}
    for hit in hits:
        sname = hit["section"]
        by_section[sname]["hit_count_total"] += 1
        term_key = (hit["term"], hit["source"])
        if term_key not in section_terms[sname]:
            section_terms[sname][term_key] = {
                "term": hit["term"],
                "source": hit["source"],
                "count": 0,
                "determination": hit["determination"],
                "section_title": hit["section_title"],
                "section_path": hit["section_path"],
            }
        section_terms[sname][term_key]["count"] += 1

        sid = hit["section_id"]
        if sid not in subsection_data:
            subsection_data[sid] = {
                "section": sname,
                "section_id": sid,
                "section_title": hit["section_title"],
                "section_path": hit["section_path"],
                "section_display": hit["section_display"],
                "hit_count_total": 0,
                "matched_terms": [],
                "_terms": {},
            }
        sub = subsection_data[sid]
        sub["hit_count_total"] += 1
        if term_key not in sub["_terms"]:
            sub["_terms"][term_key] = {
                "term": hit["term"],
                "source": hit["source"],
                "count": 0,
                "determination": hit["determination"],
            }
        sub["_terms"][term_key]["count"] += 1

    for sname in SECTION_ORDER:
        by_section[sname]["matched_terms"] = list(section_terms[sname].values())
    subsections = []
    for sub in subsection_data.values():
        sub["matched_terms"] = list(sub.pop("_terms").values())
        subsections.append(sub)

    return {
        "total_hits": len(hits),
        "sections_with_hits": [s for s in SECTION_ORDER if by_section[s]["hit_count_total"] > 0],
        "subsections_with_hits": subsections,
        "matched_terms": sorted({h["term"] for h in hits}),
        "by_section": by_section,
    }


def cooccurring_subsections(drug_hits: list[dict[str, Any]], gene_hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    drug_ids = {h["section_id"] for h in drug_hits}
    gene_ids = {h["section_id"] for h in gene_hits}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for hit in sorted(drug_hits + gene_hits, key=lambda h: (h["start"], h["end"], h["term"].lower())):
        sid = hit["section_id"]
        if sid in drug_ids and sid in gene_ids and sid not in seen:
            seen.add(sid)
            out.append({
                "section_id": sid,
                "section": hit["section"],
                "section_title": hit["section_title"],
                "section_path": hit["section_path"],
                "section_display": hit["section_display"],
            })
    return out


def nearest_hit_pair(drug_hits: list[dict[str, Any]], gene_hits: list[dict[str, Any]]) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    best_key: tuple[int, int, int, int, int] | None = None
    for d in drug_hits:
        for g in gene_hits:
            if d["end"] <= g["start"]:
                distance = g["start"] - d["end"]
                order = "drug_before_gene"
            elif g["end"] <= d["start"]:
                distance = d["start"] - g["end"]
                order = "gene_before_drug"
            else:
                distance = 0
                order = "overlap"
            key = (distance, min(d["start"], g["start"]), max(d["start"], g["start"]), d["start"], g["start"])
            if best_key is None or key < best_key:
                best_key = key
                best = {
                    "distance_char": distance,
                    "order": order,
                    "drug_term": d["term"],
                    "gene_term": g["term"],
                    "drug_hit_index": d["hit_index"],
                    "gene_hit_index": g["hit_index"],
                    "drug_section_display": d["section_display"],
                    "gene_section_display": g["section_display"],
                    "drug_start": d["start"],
                    "drug_end": d["end"],
                    "gene_start": g["start"],
                    "gene_end": g["end"],
                }
    return best


def build_row(row: dict[str, str], candidates: dict[str, dict[str, Any]], aliases: dict[str, dict[str, Any]], cache: dict[str, Any]) -> dict[str, Any]:
    record_id = (row.get("record_id") or "").strip()
    entry = cache.get(record_id, {})
    meta_info = entry.get("meta") or {}
    xml_info = entry.get("xml") or {"ok": False, "path": None, "status": None, "url": None, "error": "not_fetched", "bytes": 0, "sha256": None}

    sections: list[dict[str, Any]] = []
    section_meta: dict[str, Any] = {}
    source_mode = None
    if xml_info.get("ok") and xml_info.get("path"):
        xml_bytes = (PROJECT_ROOT / xml_info["path"]).read_bytes()
        sections, section_meta = extract_sections_from_jats(xml_bytes)
        source_mode = "full_text_xml"
    if not sections and meta_info.get("ok"):
        sections, meta_sections_meta = sections_from_meta(meta_info)
        section_meta = {**section_meta, **meta_sections_meta}
        if sections:
            source_mode = "abstract_json_only"
    if not sections:
        title = norm_space(row.get("title") or "")
        abstract = norm_space(row.get("abstract") or "")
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
        source_mode = "sheet_title_abstract_only"
        section_meta = {**section_meta, "section_determination_method": "sheet_title_abstract_only"}

    doc_text, sections = build_document(sections)
    drug_terms = drug_terms_for(row, candidates)
    gene_terms = gene_terms_for(row, aliases)
    drug_patterns = compile_patterns(drug_terms)
    gene_patterns = compile_patterns(gene_terms)
    drug_hit_list = find_hit_spans(doc_text, drug_patterns, sections)
    gene_hit_list = find_hit_spans(doc_text, gene_patterns, sections)
    drug_hits = summarize_hits(drug_hit_list)
    gene_hits = summarize_hits(gene_hit_list)
    co = cooccurring_subsections(drug_hit_list, gene_hit_list)
    nearest = nearest_hit_pair(drug_hit_list, gene_hit_list)

    # section parse confidence flag (factual)
    method = section_meta.get("section_determination_method")
    if source_mode == "full_text_xml" and method == "jats_xml_tags":
        parse_confidence = "high_xml_sections"
    elif source_mode == "full_text_xml":
        parse_confidence = "low_xml_unsectioned_or_partial"
    elif source_mode == "abstract_json_only":
        parse_confidence = "abstract_only_no_fulltext_sections"
    elif source_mode == "sheet_title_abstract_only":
        parse_confidence = "sheet_title_abstract_only_no_fetch"
    else:
        parse_confidence = "unknown"

    # same-work flag for rows 12/16 per user note (data rows 12 and 16 in blinded sheet)
    sheet_row = int(row["_sheet_row"])
    data_row = int(row["_data_row"])
    same_work_note = None
    if data_row in (12, 16):
        same_work_note = "USER_FLAGGED_SAME_WORK_CHECK_ROWS_12_16_DATA_ROWS_1_BASED"

    return {
        "pair_id": row["pair_id"],
        "candidate_id": row.get("candidate_id", ""),
        "drug_name": row.get("drug_name", ""),
        "gene_symbol": row.get("gene_symbol", ""),
        "disease_name": row.get("disease_name", ""),
        "record_id": record_id,
        "source_url": row.get("source_url", ""),
        "sheet_row_number": sheet_row,
        "data_row_number_1_based": data_row,
        "drug_terms_searched": [t["term"] for t in drug_terms],
        "drug_term_sources": drug_terms,
        "gene_terms_searched": [t["term"] for t in gene_terms],
        "gene_term_sources": gene_terms,
        "document_char_length": len(doc_text),
        "drug_total_hits": drug_hits["total_hits"],
        "drug_sections_with_hits": drug_hits["sections_with_hits"],
        "drug_subsections_with_hits": [
            {"section_id": s["section_id"], "section_display": s["section_display"], "hit_count_total": s["hit_count_total"]}
            for s in drug_hits["subsections_with_hits"]
        ],
        "drug_matched_terms": drug_hits["matched_terms"],
        "gene_total_hits": gene_hits["total_hits"],
        "gene_sections_with_hits": gene_hits["sections_with_hits"],
        "gene_subsections_with_hits": [
            {"section_id": s["section_id"], "section_display": s["section_display"], "hit_count_total": s["hit_count_total"]}
            for s in gene_hits["subsections_with_hits"]
        ],
        "gene_matched_terms": gene_hits["matched_terms"],
        "same_subsection_cooccurrence": co,
        "same_subsection_cooccurrence_count": len(co),
        "nearest_drug_gene_char_distance": nearest["distance_char"] if nearest else None,
        "nearest_drug_gene_pair": nearest,
        "nearest_drug_gene_distance_basis": "gap_between_nearest_edges_in_normalized_document_text; 0=overlap; null=one_side_has_no_hits",
        "hit_snippet_radius_chars": SNIPPET_RADIUS_CHARS,
        "section_parse_confidence": parse_confidence,
        "section_determination_method": method,
        "source_mode": source_mode,
        "fetch": {"xml": {k:v for k,v in xml_info.items() if k!='sha256'}, "metadata": {k:v for k,v in meta_info.items() if k not in ('sha256', 'result', 'fullTextUrlList', 'abstractText', 'title', 'authorString')}},
        "fetch_sha256": {"xml": xml_info.get("sha256"), "metadata": meta_info.get("sha256")},
        "same_work_manual_flag": same_work_note,
        "drug_hits": drug_hit_list,
        "gene_hits": gene_hit_list,
        "drug_hits_by_section": {s: {"hit_count_total": drug_hits["by_section"][s]["hit_count_total"], "matched_terms": drug_hits["by_section"][s]["matched_terms"]} for s in SECTION_ORDER},
        "gene_hits_by_section": {s: {"hit_count_total": gene_hits["by_section"][s]["hit_count_total"], "matched_terms": gene_hits["by_section"][s]["matched_terms"]} for s in SECTION_ORDER},
        "drug_hits_by_subsection": drug_hits["subsections_with_hits"],
        "gene_hits_by_subsection": gene_hits["subsections_with_hits"],
        "notes": "Mechanical term-location index only. No labels. No interpretation. Hit offsets are in normalized document text; snippets are generated by the local tool, not stored here.",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sheet", type=Path, default=BLINDED_SHEET)
    ap.add_argument("--out-csv", type=Path, default=OUT_CSV)
    ap.add_argument("--out-json", type=Path, default=OUT_JSON)
    ap.add_argument("--out-manifest", type=Path, default=OUT_MANIFEST)
    ap.add_argument("--max-rows", type=int, default=0)
    ap.add_argument("--start-row", type=int, default=1, help="1-based data row to start at")
    ap.add_argument("--end-row", type=int, default=0, help="1-based data row to end at (inclusive); 0=all")
    ap.add_argument("--cache-only", action="store_true", help="Rebuild from cached metadata/XML only; do not fetch")
    args = ap.parse_args()

    rows = load_blinded_rows()
    if args.end_row:
        rows = [r for r in rows if int(r["_data_row"]) <= args.end_row]
    if args.start_row > 1:
        rows = [r for r in rows if int(r["_data_row"]) >= args.start_row]
    if args.max_rows:
        rows = rows[:args.max_rows]
    candidates = load_candidate_terms()
    aliases = load_gene_aliases()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    cache: dict[str, dict[str, Any]] = {}

    def prefetch_one(row: dict[str, str]) -> tuple[str, dict[str, Any]]:
        rid = (row.get("record_id") or "").strip()
        meta_p = cache_path(rid, ".metadata.json")
        xml_p = cache_path(rid, ".fulltext.xml")
        entry: dict[str, Any] = {}
        if meta_p.exists():
            b = meta_p.read_bytes()
            meta = {"url": None, "query": build_search_query(rid), "status": 200, "error": None,
                    "bytes": len(b), "sha256": sha256_bytes(b), "ok": False,
                    "path": relpath(meta_p), "cached": True}
            parsed = meta_from_payload(b, rid)
            if parsed:
                meta.update(parsed)
            entry["meta"] = meta
        elif rid.upper().startswith("PMID:"):
            old_p = CACHE_DIR / f"PMID_{rid[5:].strip()}.abstract.json"
            if old_p.exists():
                b = old_p.read_bytes()
                meta = {"url": None, "query": build_search_query(rid), "status": 200, "error": None,
                        "bytes": len(b), "sha256": sha256_bytes(b), "ok": False,
                        "path": relpath(old_p), "cached": True, "legacy_cache": True}
                parsed = meta_from_payload(b, rid)
                if parsed:
                    meta.update(parsed)
                entry["meta"] = meta
            else:
                entry["meta"] = fetch_europe_pmc_metadata(rid) if not args.cache_only else {"ok": False, "path": None, "status": None, "error": "cache_only_no_metadata"}
        else:
            entry["meta"] = fetch_europe_pmc_metadata(rid) if not args.cache_only else {"ok": False, "path": None, "status": None, "error": "cache_only_no_metadata"}

        if xml_p.exists():
            b = xml_p.read_bytes()
            entry["xml"] = {"url": None, "status": 200, "error": None, "bytes": len(b), "sha256": sha256_bytes(b), "ok": True, "path": relpath(xml_p), "cached": True}
        else:
            pmcid = entry["meta"].get("pmcid") if entry.get("meta") else None
            if entry["meta"].get("ok") and pmcid and not args.cache_only:
                entry["xml"] = fetch_europe_pmc_xml(rid, pmcid)
            else:
                entry["xml"] = {"url": None, "status": None, "error": "cache_only_or_no_pmcid" if args.cache_only else "no_pmcid_or_no_metadata", "bytes": 0, "sha256": None, "ok": False, "path": None}
        return rid, entry

    max_workers = min(4, max(1, len(rows)))
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(prefetch_one, r): r for r in rows}
        done = 0
        for fut in as_completed(futures):
            rid, entry = fut.result()
            cache[rid] = entry
            done += 1
            meta = entry.get("meta") or {}
            xml = entry.get("xml") or {}
            print(f"[prefetch {done}/{len(rows)}] {rid} meta={meta.get('status')} pmcid={meta.get('pmcid')} xml={xml.get('status')}", flush=True)

    results = []
    for i, row in enumerate(rows, 1):
        res = build_row(row, candidates, aliases, cache)
        results.append(res)
        print(f"[index {i}/{len(rows)}] {res['record_id']} mode={res['source_mode']} drug_hits={res['drug_total_hits']} gene_hits={res['gene_total_hits']} nearest_char={res['nearest_drug_gene_char_distance']} cooccur_subsections={res['same_subsection_cooccurrence_count']}", flush=True)

    # CSV (flat)
    def fmt_subs(items: list[dict[str, Any]]) -> str:
        return " | ".join(f"{i['section_display']} ({i['hit_count_total']})" for i in items)

    def fmt_co(items: list[dict[str, Any]]) -> str:
        return " | ".join(i["section_display"] for i in items)

    fieldnames = [
        "pair_id","candidate_id","drug_name","gene_symbol","disease_name","record_id","source_url",
        "sheet_row_number","data_row_number_1_based","document_char_length",
        "drug_terms_searched","drug_total_hits","drug_sections_with_hits","drug_subsections_with_hits","drug_matched_terms",
        "gene_terms_searched","gene_total_hits","gene_sections_with_hits","gene_subsections_with_hits","gene_matched_terms",
        "same_subsection_cooccurrence","same_subsection_cooccurrence_count",
        "nearest_drug_gene_char_distance","nearest_drug_gene_pair","nearest_drug_gene_distance_basis",
        "hit_snippet_radius_chars",
        "section_parse_confidence","section_determination_method","source_mode",
        "fulltext_xml_cached_path","fulltext_xml_status","metadata_cached_path","metadata_status",
        "same_work_manual_flag","notes"
    ]
    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in results:
            w.writerow({
                "pair_id": r["pair_id"],
                "candidate_id": r["candidate_id"],
                "drug_name": r["drug_name"],
                "gene_symbol": r["gene_symbol"],
                "disease_name": r["disease_name"],
                "record_id": r["record_id"],
                "source_url": r["source_url"],
                "sheet_row_number": r["sheet_row_number"],
                "data_row_number_1_based": r["data_row_number_1_based"],
                "document_char_length": r["document_char_length"],
                "drug_terms_searched": " | ".join(r["drug_terms_searched"]),
                "drug_total_hits": r["drug_total_hits"],
                "drug_sections_with_hits": " | ".join(r["drug_sections_with_hits"]),
                "drug_subsections_with_hits": fmt_subs(r["drug_subsections_with_hits"]),
                "drug_matched_terms": " | ".join(r["drug_matched_terms"]),
                "gene_terms_searched": " | ".join(r["gene_terms_searched"]),
                "gene_total_hits": r["gene_total_hits"],
                "gene_sections_with_hits": " | ".join(r["gene_sections_with_hits"]),
                "gene_subsections_with_hits": fmt_subs(r["gene_subsections_with_hits"]),
                "gene_matched_terms": " | ".join(r["gene_matched_terms"]),
                "same_subsection_cooccurrence": fmt_co(r["same_subsection_cooccurrence"]),
                "same_subsection_cooccurrence_count": r["same_subsection_cooccurrence_count"],
                "nearest_drug_gene_char_distance": r["nearest_drug_gene_char_distance"] if r["nearest_drug_gene_char_distance"] is not None else "",
                "nearest_drug_gene_pair": json.dumps(r["nearest_drug_gene_pair"], ensure_ascii=False) if r["nearest_drug_gene_pair"] else "",
                "nearest_drug_gene_distance_basis": r["nearest_drug_gene_distance_basis"],
                "hit_snippet_radius_chars": r["hit_snippet_radius_chars"],
                "section_parse_confidence": r["section_parse_confidence"],
                "section_determination_method": r["section_determination_method"] or "",
                "source_mode": r["source_mode"],
                "fulltext_xml_cached_path": (r["fetch"]["xml"] or {}).get("path") or "",
                "fulltext_xml_status": (r["fetch"]["xml"] or {}).get("status") or "",
                "metadata_cached_path": (r["fetch"]["metadata"] or {}).get("path") or "",
                "metadata_status": (r["fetch"]["metadata"] or {}).get("status") or "",
                "same_work_manual_flag": r["same_work_manual_flag"] or "",
                "notes": r["notes"],
            })

    args.out_json.write_text(json.dumps({
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "blinded_sheet": str(BLINDED_SHEET.relative_to(PROJECT_ROOT)).replace("\\","/"),
        "blinded_sheet_sha256": sha256_file(BLINDED_SHEET),
        "n_rows": len(results),
        "rows": results,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    manifest = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool": "scripts/week11/build_term_location_index.py",
        "purpose": "Mechanical term-location index for Week 11 blinded annotation. Reports where drug/gene terms appear; no labels, no interpretation.",
        "schema_version": 2,
        "hit_snippet_radius_chars": SNIPPET_RADIUS_CHARS,
        "hit_distance_basis": "gap between nearest drug/gene hit edges in normalized document text; 0=overlap",
        "inputs": {
            "blinded_sheet": str(BLINDED_SHEET.relative_to(PROJECT_ROOT)).replace("\\","/"),
            "blinded_sheet_sha256": sha256_file(BLINDED_SHEET),
            "candidates_csv": str(CANDIDATES_CSV.relative_to(PROJECT_ROOT)).replace("\\","/"),
            "candidates_csv_sha256": sha256_file(CANDIDATES_CSV) if CANDIDATES_CSV.exists() else None,
            "gene_aliases_json": str(ALIASES_JSON.relative_to(PROJECT_ROOT)).replace("\\","/"),
            "gene_aliases_json_sha256": sha256_file(ALIASES_JSON) if ALIASES_JSON.exists() else None,
        },
        "outputs": {
            "index_csv": relpath(args.out_csv),
            "index_csv_sha256": sha256_file(args.out_csv),
            "index_json": relpath(args.out_json),
            "index_json_sha256": sha256_file(args.out_json),
        },
        "cache_dir": str(CACHE_DIR.relative_to(PROJECT_ROOT)).replace("\\","/"),
        "rows": len(results),
        "source_modes": {},
        "section_parse_confidence_counts": {},
        "same_work_manual_flags": [],
    }
    for r in results:
        manifest["source_modes"][r["source_mode"]] = manifest["source_modes"].get(r["source_mode"], 0) + 1
        manifest["section_parse_confidence_counts"][r["section_parse_confidence"]] = manifest["section_parse_confidence_counts"].get(r["section_parse_confidence"], 0) + 1
        if r["same_work_manual_flag"]:
            manifest["same_work_manual_flags"].append({"pair_id": r["pair_id"], "record_id": r["record_id"], "sheet_row_number": r["sheet_row_number"], "data_row_number_1_based": r["data_row_number_1_based"], "flag": r["same_work_manual_flag"]})
    # include content hashes of cached files
    cache_files = []
    for p in sorted(CACHE_DIR.glob('*')):
        if p.is_file():
            cache_files.append({"path": str(p.relative_to(PROJECT_ROOT)).replace("\\","/"), "sha256": sha256_file(p), "bytes": p.stat().st_size})
    manifest["cache_files"] = cache_files
    manifest["manifest_self_note"] = "manifest contains hashes of index outputs and cached inputs/files; manifest hash can be computed by consumers after write"
    args.out_manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # methods note
    note = f"""# Week 11 term-location index (mechanical)

This artifact reports **where** drug and gene terms appear in fetched publication text for the 48 blinded Week 11 annotation rows.
It does **not** report labels, does **not** interpret evidence, and must not be used as an annotation decision.

## Inputs (blinded / allowed)
- Blinded sheet: `{manifest['inputs']['blinded_sheet']}` (sha256 `{manifest['inputs']['blinded_sheet_sha256']}`)
- Candidate drug search terms: `{manifest['inputs']['candidates_csv']}` (sha256 `{manifest['inputs']['candidates_csv_sha256']}`)
- Gene aliases (UniProt + transparent manual common aliases): `{manifest['inputs']['gene_aliases_json']}` (sha256 `{manifest['inputs']['gene_aliases_json_sha256']}`)

## Not used
- `retrieval_strategy_key.csv` (not read)
- `retrieval_strategy_manifest.csv` (not read)
- `retrieval_records.jsonl` (not read)

## Method
- Drug terms: blinded-sheet drug name + Week 10 candidate search terms + mechanical name variants.
- Gene terms: blinded-sheet gene symbol + UniProt gene names/synonyms + UniProt protein/alternative names + a small transparent manual alias list (e.g. 5-HT2B, hERG, KOR).
- Matching: case-insensitive boundary-aware regex over normalized document text; every hit is retained with its character offsets and source subsection.
- Section source: Europe PMC full-text JATS XML when available (`jats_xml_tags` / `jats_xml_body_only`), else Europe PMC abstract JSON (`europepmc_json:*`), else sheet title/abstract only.
- Document offsets: section texts are joined in document order with two newlines; offsets refer to that normalized document string.
- Subsection co-occurrence: list of subsections where both a drug term and a gene term have >=1 hit. Empty list means no co-occurring subsection was found by this mechanical pass (not a label).
- Distance: `nearest_drug_gene_char_distance` is the gap between the nearest drug and gene hit edges; `0` means overlapping spans and `null` means one side has no hits.
- Snippets: the committed index stores offsets only. The local annotation tool generates {SNIPPET_RADIUS_CHARS} characters either side of every hit, in document order, without filtering or ranking; raw snippets are not stored in this artifact.

## Outputs
- CSV: `{manifest['outputs']['index_csv']}` (sha256 `{manifest['outputs']['index_csv_sha256']}`)
- JSON: `{manifest['outputs']['index_json']}` (sha256 `{manifest['outputs']['index_json_sha256']}`)
- Manifest: `reports/week11/term_location_index_manifest.json`
- Cached full texts/abstract JSON: `{manifest['cache_dir']}/` ({len(cache_files)} files)

## Counts
- Rows: {len(results)}
- Source modes: {json.dumps(manifest['source_modes'], ensure_ascii=False)}
- Section parse confidence: {json.dumps(manifest['section_parse_confidence_counts'], ensure_ascii=False)}

## Same-work flag
User requested a same-work flag for rows 12 and 16. The index records this as a manual flag on data rows 12 and 16 (sheet rows 13 and 17) with their record IDs/titles unchanged; it does not merge or relabel records.
"""
    OUT_METHODS_NOTE.write_text(note, encoding='utf-8')
    print(f"Wrote {args.out_csv}")
    print(f"Wrote {args.out_json}")
    print(f"Wrote {args.out_manifest}")
    print(f"Wrote {OUT_METHODS_NOTE}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
