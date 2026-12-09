from scripts.week11.build_term_location_index import (
    build_document,
    cooccurring_subsections,
    compile_patterns,
    find_hit_spans,
    nearest_hit_pair,
    snippet_for_hit,
    summarize_hits,
)


def _sections():
    return [
        {
            "section": "methods",
            "section_id": "sec_1",
            "section_title": "Drugs.",
            "section_display": "Methods \u2014 Drugs.",
            "text": "taurolidine was given.",
            "determination": "test",
        },
        {
            "section": "methods",
            "section_id": "sec_2",
            "section_title": "Receptor assays.",
            "section_display": "Methods \u2014 Receptor assays.",
            "text": "HTR2B was measured.",
            "determination": "test",
        },
    ]


def test_build_document_offsets_and_snippet_radius():
    doc, sections = build_document(_sections())
    assert doc == "taurolidine was given.\n\nHTR2B was measured."
    assert sections[0]["char_start"] == 0
    assert sections[0]["char_end"] == len("taurolidine was given.")
    assert sections[1]["char_start"] == len("taurolidine was given.") + 2
    hit = {"start": sections[0]["char_start"], "end": sections[0]["char_start"] + len("taurolidine")}
    snippet = snippet_for_hit(doc, hit, radius=5)
    assert snippet["snippet"] == "taurolidine was "
    assert snippet["snippet_start"] == 0
    assert snippet["snippet_end"] == 16


def test_hit_spans_keep_subsection_and_document_order():
    doc, sections = build_document(_sections())
    patterns = compile_patterns([
        {"term": "taurolidine", "source": "drug"},
        {"term": "HTR2B", "source": "gene"},
    ])
    drug_hits = find_hit_spans(doc, [patterns[0]], sections)
    gene_hits = find_hit_spans(doc, [patterns[1]], sections)
    assert [h["section_display"] for h in drug_hits] == ["Methods \u2014 Drugs."]
    assert [h["section_display"] for h in gene_hits] == ["Methods \u2014 Receptor assays."]
    assert cooccurring_subsections(drug_hits, gene_hits) == []
    assert nearest_hit_pair(drug_hits, gene_hits)["distance_char"] == gene_hits[0]["start"] - drug_hits[0]["end"]

    drug_summary = summarize_hits(drug_hits)
    gene_summary = summarize_hits(gene_hits)
    assert drug_summary["sections_with_hits"] == ["methods"]
    assert gene_summary["sections_with_hits"] == ["methods"]
    assert len(drug_summary["subsections_with_hits"]) == 1
    assert len(gene_summary["subsections_with_hits"]) == 1


def test_all_hits_are_retained_in_document_order_without_relevance_filtering():
    sections = [
        {
            "section": "results_figures_tables",
            "section_id": "sec_1",
            "section_title": "Results.",
            "section_display": "Results.",
            "text": "HTR2B appeared. taurolidine appeared. HTR2B appeared again.",
            "determination": "test",
        }
    ]
    doc, sections = build_document(sections)
    patterns = compile_patterns([
        {"term": "HTR2B", "source": "gene"},
        {"term": "taurolidine", "source": "drug"},
    ])
    hits = find_hit_spans(doc, patterns, sections)
    assert [h["term"] for h in hits] == ["HTR2B", "taurolidine", "HTR2B"]
    assert [h["hit_index"] for h in hits] == [1, 2, 3]
    assert [h["start"] for h in hits] == sorted(h["start"] for h in hits)


def test_same_subsection_cooccurrence_reports_the_subsection():
    sections = [
        {
            "section": "methods",
            "section_id": "sec_1",
            "section_title": "Heroin Self-Administration Behavior.",
            "section_display": "Methods \u2014 Heroin Self-Administration Behavior.",
            "text": "taurolidine and HTR2B were measured together.",
            "determination": "test",
        }
    ]
    doc, sections = build_document(sections)
    patterns = compile_patterns([
        {"term": "taurolidine", "source": "drug"},
        {"term": "HTR2B", "source": "gene"},
    ])
    drug_hits = find_hit_spans(doc, [patterns[0]], sections)
    gene_hits = find_hit_spans(doc, [patterns[1]], sections)
    co = cooccurring_subsections(drug_hits, gene_hits)
    assert co == [{
        "section_id": "sec_1",
        "section": "methods",
        "section_title": "Heroin Self-Administration Behavior.",
        "section_path": [],
        "section_display": "Methods \u2014 Heroin Self-Administration Behavior.",
    }]
