"""CIP-0001: web-published reports are routed via 00_fetch -> 01_chunk as markdown."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from _compute import seed_corpus_metadata, segment_target
from analysis import source_fetch as fetch_sources

ROOT = Path(__file__).resolve().parents[1]

SOURCES = yaml.safe_load((ROOT / "_data/corpus/sources.yml").read_text())
METADATA = yaml.safe_load((ROOT / "_data/corpus/corpus_metadata.yml").read_text())
META_BY_NAME = {m["Name"]: m for m in METADATA}
HTML_NAMES = {e["Name"] for e in SOURCES if e["kind"] == "html"}


def test_every_source_has_a_known_kind():
    assert {e["kind"] for e in SOURCES} <= {"pdf", "html"}
    assert len(HTML_NAMES) == 7


def test_html_entries_split_static_hashes_and_fetched_date_across_input_and_output():
    for e in SOURCES:
        if e["kind"] != "html":
            continue
        assert e["filename"] == f"html/{e['Name']}.md"
        assert e["html_scope"] in ("main", "body")
        for key in ("sha256_html", "sha256", "sha256_print"):
            assert e.get(key), (e["Name"], key)
        assert "retrieved" not in e
        assert META_BY_NAME[e["Name"]].get("retrieved"), e["Name"]


def test_segment_target_routes_html_to_markdown_and_preserves_doc_id():
    assert len(SOURCES) == 71
    for src in SOURCES:
        target = segment_target(
            name=src["Name"],
            filename=src.get("filename"),
            kind=src.get("kind"),
        )
        if src["Name"] in HTML_NAMES:
            assert target["segment_path"] == f"html/{src['Name']}.md"
            assert target["segment_reader"] == "markdown"
        else:
            assert target["segment_path"] == f"pdfs/{src['Name']}.pdf"
            assert target["segment_reader"] == "pdf"
        assert META_BY_NAME[src["Name"]]["doc_id"] == f"{src['Name']}.pdf"


def test_segment_target_and_seed_corpus_metadata_defaults():
    assert segment_target("x", None, None) == {
        "segment_path": "pdfs/x.pdf",
        "segment_reader": "pdf",
    }
    seeded = seed_corpus_metadata(
        name="x",
        seed_year=2016,
        seed_technology="Nanotechnology",
        seed_technology_data_split="Nanotechnology",
        year=None,
        technology="",
        technology_data_split=float("nan"),
        doc_id=None,
    )
    assert seeded == {
        "year": 2016,
        "technology": "Nanotechnology",
        "technology_data_split": "Nanotechnology",
        "doc_id": "x.pdf",
    }
    reviewed = seed_corpus_metadata(
        name="x",
        seed_year=2016,
        seed_technology="Nanotechnology",
        seed_technology_data_split="Nanotechnology",
        year=2006,
        technology="Nanotechnology",
        technology_data_split="Nanotechnology",
        doc_id="x.pdf",
    )
    assert reviewed["year"] == 2006


def test_markdown_conversion_segments_like_a_pdf_unit(tmp_path):
    pytest.importorskip("lynguine.access.documents.segment")
    from lynguine.access.documents.segment import document_segment

    para = " ".join(["Participants discussed the benefits and concerns of new technology."] * 8)
    page = ("<html><body><main><h1>Report</h1>" + "".join(f"<p>{para} Point {i}.</p>" for i in range(4)) + "</main></body></html>").encode()
    (tmp_path / "html").mkdir()
    (tmp_path / "html/r.md").write_text(fetch_sources.html_to_markdown(page), encoding="utf-8")
    units = document_segment(
        "html/r.md",
        strategy="pub_dialogue.v1",
        aspect="body_chunks",
        reader="markdown",
        root=str(tmp_path),
        on_sparse_text="warn",
        min_chunk_words=40,
    )
    assert len(units) >= 4
    assert len({u["unit_id"] for u in units}) == len(units)
    assert all(u["text"].strip() and u["word_count"] >= 40 for u in units)
    assert not any("source_url" in u["text"] for u in units)  # frontmatter is not chunked
