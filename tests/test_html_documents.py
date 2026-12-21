"""CIP-0001: web-published reports are catalogued and segmented as markdown."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


from analysis import source_fetch as fetch_sources
builder = _load("build_documents_from_metadata")

SOURCES = yaml.safe_load((ROOT / "_data/corpus/sources.yml").read_text())
CATALOG = yaml.safe_load((ROOT / "_data/corpus/documents.example.yml").read_text())
HTML_NAMES = {e["Name"] for e in SOURCES if e["kind"] == "html"}


def test_every_source_has_a_known_kind():
    assert {e["kind"] for e in SOURCES} <= {"pdf", "html"}
    assert len(HTML_NAMES) == 7


def test_html_entries_record_provenance():
    for e in SOURCES:
        if e["kind"] != "html":
            continue
        assert e["filename"] == f"html/{e['Name']}.md"
        assert e["html_scope"] in ("main", "body")
        for key in ("retrieved", "sha256_html", "sha256", "sha256_print"):
            assert e.get(key), (e["Name"], key)


def test_catalog_reads_html_documents_as_markdown_with_stable_doc_id():
    assert len(CATALOG) == 66
    for doc in CATALOG:
        if doc["Name"] in HTML_NAMES:
            assert doc["filename"] == f"html/{doc['Name']}.md"
            assert doc["reader"] == "markdown"
        else:
            assert doc["filename"] == f"pdfs/{doc['Name']}.pdf"
            assert doc["reader"] == "pdf"
        assert doc["doc_id"] == f"{doc['Name']}.pdf"


def test_document_location_defaults_to_pdf_without_sources():
    assert builder.document_location("x", {}) == ("pdfs/x.pdf", "pdf")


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
