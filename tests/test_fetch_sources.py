"""Offline tests for analysis/source_fetch.py and its two entry points (CIP-0001)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = (ROOT / "tests/fixtures/page.html").read_bytes()

from analysis import source_fetch as fetch_sources


def _split(markdown: str) -> tuple[dict, str]:
    _, front, body = markdown.split("---\n", 2)
    return yaml.safe_load(front), body


def test_main_scope_keeps_content_and_drops_chrome():
    meta, body = _split(fetch_sources.html_to_markdown(FIXTURE, source_url="u", retrieved="2026-12-21"))
    assert meta == {
        "source_url": "u",
        "retrieved": "2026-12-21",
        "html_scope": "main",
        "title": "Example report - Site",
    }
    assert "# Example report" in body
    assert "First paragraph with a link and wrapped text." in body
    assert "/target" not in body
    for absent in ("Cookie banner", "Footer chrome", "should not appear", "enable javascript", "chart"):
        assert absent not in body


def test_body_scope_keeps_page_chrome_but_not_scripts():
    _, body = _split(fetch_sources.html_to_markdown(FIXTURE, scope="body"))
    assert "Cookie banner text" in body and "Footer chrome" in body
    assert "should not appear" not in body


def test_main_falls_back_to_body_without_main_element():
    page = b"<html><body><p>Only body text.</p></body></html>"
    _, body = _split(fetch_sources.html_to_markdown(page))
    assert "Only body text." in body


def test_paragraphs_and_list_items_are_one_line_each():
    _, body = _split(fetch_sources.html_to_markdown(FIXTURE))
    lines = [ln for ln in body.splitlines() if ln.strip()]
    assert "* Item one" in lines and "* Item two" in lines
    assert any(ln.startswith("| All | 42% |") for ln in lines)


def test_unknown_scope_is_rejected():
    with pytest.raises(ValueError):
        fetch_sources.html_to_markdown(FIXTURE, scope="page")


def test_merge_output_row_never_copies_input_only_fields(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import fetch_sources as cli
    finally:
        sys.path.pop(0)
    entry = {
        "Name": "a",
        "filename": "a.pdf",
        "kind": "pdf",
        "source_url": "https://example.org/a.pdf",
        "seed_year": 2020,
        "seed_technology": "AI",
    }
    result = {
        "status": "fetched",
        "url_used": "https://example.org/a.pdf",
        "bytes": 42,
        "sha256": "abc",
        "hash_status": "identical",
        "note": "identical to analysed copy",
        "record": {"retrieved": "2026-12-21"},
    }
    row = cli._merge_output_row(
        {"year": 2021, "technology": "Nuclear", "fetch_notes": "checked"},
        entry,
        result,
        tmp_path,
        None,
    )
    assert row["Name"] == "a"
    # sources.yml wins over a stale value already in the output store (CIP-0005).
    assert row["year"] == 2020 and row["technology"] == "AI"
    assert "technology_data_split" not in row
    assert row["status"] == "fetched" and row["retrieved"] == "2026-12-21"
    assert row["fetch_note"] == "identical to analysed copy"
    assert row["fetch_notes"] == "checked"
    assert "source_url" not in row and "filename" not in row and "seed_year" not in row


def test_fetch_html_entry_writes_raw_and_markdown(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_sources, "fetch_html", lambda url: (FIXTURE, url))
    entry = {"Name": "x", "filename": "html/x.md", "source_url": "https://example.org/x"}
    result = fetch_sources.fetch_html_entry(entry, tmp_path)
    assert result["status"] == "fetched" and result["note"] == "first fetch"
    assert (tmp_path / "html/x.html").read_bytes() == FIXTURE
    assert (tmp_path / "html/x.md").read_text().startswith("---\n")
    assert result["record"]["sha256_html"] == hashlib.sha256(FIXTURE).hexdigest()
    assert result["sha256"] == result["record"]["sha256_html"]
    assert fetch_sources.fetch_html_entry(entry, tmp_path)["status"] == "present"


def test_fetch_source_pdf_reports_hash_status(tmp_path, monkeypatch):
    data = b"%PDF-1.4 fake"
    monkeypatch.setattr(fetch_sources, "fetch_pdf", lambda url: (data, url))
    entry = {
        "filename": "a.pdf",
        "source_url": "https://example.org/a.pdf",
        "kind": "pdf",
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    result = fetch_sources.fetch_source(entry, tmp_path)
    assert (tmp_path / "pdfs/a.pdf").read_bytes() == data
    assert result["status"] == "fetched" and result["hash_status"] == "identical"
    present = fetch_sources.fetch_source(entry, tmp_path)
    assert present["status"] == "present" and present["hash_status"] == "identical"
    assert present["bytes"] == len(data)
    changed = dict(entry, sha256="0" * 64)
    forced = fetch_sources.fetch_source(changed, tmp_path, force=True)
    assert forced["hash_status"] == "differs"


def test_fetch_source_dry_run_skip_and_failure(tmp_path, monkeypatch):
    entry = {"filename": "a.pdf", "source_url": "https://example.org/a.pdf", "kind": "pdf"}
    assert fetch_sources.fetch_source(entry, tmp_path, dry_run=True)["status"] == "would_fetch"
    assert not (tmp_path / "pdfs").exists()
    printed = dict(entry, kind="html_print")
    assert fetch_sources.fetch_source(printed, tmp_path)["status"] == "skipped"

    def boom(url):
        raise RuntimeError("blocked")

    monkeypatch.setattr(fetch_sources, "fetch_pdf", boom)
    result = fetch_sources.fetch_source(entry, tmp_path)
    assert result["status"] == "failed" and "blocked" in result["note"]


def test_candidate_wraps_the_library_and_coerces_missing_values(tmp_path, monkeypatch):
    from _compute import fetch_source

    monkeypatch.setattr(fetch_sources, "fetch_html", lambda url: (FIXTURE, url))
    out = fetch_source(
        filename="html/x.md",
        source_url="https://example.org/x",
        kind="html",
        html_scope=float("nan"),
        sha256=None,
        sha256_html=None,
        verification=None,
        root=str(tmp_path),
        refresh=float("nan"),
    )
    assert out["status"] == "fetched" and out["bytes"] == len(FIXTURE)
    assert out["local_file"] == "html/x.html" and out["fetched"] == "yes"
    assert out["refresh"] is False
    assert out["hash_status"] == "unrecorded" and out["retrieved"]
    assert out["fetch_note"] == "first fetch"
    assert (tmp_path / "html/x.md").is_file()
    assert set(out) == set(fetch_source.__candidate__["spec"].outputs)


def test_presence_greys_fetch_unless_refresh(tmp_path):
    from _compute import source_presence

    args = dict(filename="a.pdf", kind="pdf", root=str(tmp_path))
    assert source_presence(**args, refresh=None) == {"local_file": "", "fetched": "", "year_hint": ""}
    (tmp_path / "pdfs").mkdir()
    (tmp_path / "pdfs/a.pdf").write_bytes(b"%PDF")
    assert source_presence(**args, refresh=None) == {"local_file": "pdfs/a.pdf", "fetched": "yes", "year_hint": ""}
    assert source_presence(**args, refresh=True)["fetched"] == ""
    (tmp_path / "html").mkdir()
    (tmp_path / "html/x.md").write_text("md")
    html = dict(filename="html/x.md", kind="html", root=str(tmp_path))
    assert source_presence(**html)["local_file"] == ""
    (tmp_path / "html/x.html").write_bytes(FIXTURE)
    assert source_presence(**html)["local_file"] == "html/x.html"


def test_year_hint_reads_the_file_not_the_filename(tmp_path):
    import fitz

    entry = {"Name": "a", "filename": "a.pdf", "kind": "pdf"}
    assert fetch_sources.year_hint(entry, tmp_path) == ""
    (tmp_path / "pdfs").mkdir()
    doc = fitz.open()
    doc.new_page()
    doc.set_metadata({"creationDate": "D:20070315120000"})
    doc.save(tmp_path / "pdfs/a.pdf")
    assert fetch_sources.year_hint(entry, tmp_path) == "2007-03-15 (PDF created)"
    page = b'<html><head><meta property="article:published_time" content="2009-05-01T00:00:00Z"></head></html>'
    (tmp_path / "html").mkdir()
    (tmp_path / "html/x.md").write_text("md")
    (tmp_path / "html/x.html").write_bytes(page)
    html = {"Name": "x", "filename": "html/x.md", "kind": "html"}
    assert fetch_sources.year_hint(html, tmp_path) == "2009-05-01 (page published)"


def test_corpus_metadata_covers_every_source_once_without_duplicating_input_fields():
    meta = yaml.safe_load((ROOT / "_data/corpus/corpus_metadata.yml").read_text())
    sources = yaml.safe_load((ROOT / "_data/corpus/sources.yml").read_text())
    names = [m["Name"] for m in meta]
    assert len(names) == len(set(names)) == 73
    assert set(names) == {s["Name"] for s in sources}
    assert all(isinstance(m["year"], int) and m["technology"] for m in meta)
    by_name = {m["Name"]: m for m in meta}
    by_src = {s["Name"]: s for s in sources}
    assert by_name["2006_EA_Nanotechnology_and_Environment"]["year"] == 2006
    # sources.yml is where a year or label is edited; the output store copies it.
    for name, s in by_src.items():
        assert (by_name[name]["year"], by_name[name]["technology"]) == (s["seed_year"], s["seed_technology"])
    # Output store never duplicates static input fields; input store never holds runtime state.
    input_only = {"source_url", "publisher", "title", "filename", "kind", "sha256", "notes", "seed_year"}
    for m in meta:
        assert not (set(m) & input_only), m["Name"]
    for s in sources:
        assert "retrieved" not in s and "fetched" not in s


def test_command_line_wrapper_dry_run_and_refuses_in_place_output(tmp_path, capsys, monkeypatch):
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import fetch_sources as cli
    finally:
        sys.path.pop(0)
    sources = tmp_path / "s.yml"
    output = tmp_path / "o.yml"
    sources_text = "- Name: a\n  filename: a.pdf\n  kind: pdf\n  source_url: https://example.org/a.pdf\n"
    sources.write_text(sources_text, encoding="utf-8")
    argv = ["fetch_sources.py", "--sources", str(sources), "--files-root", str(tmp_path), "--dry-run"]
    old = sys.argv
    sys.argv = argv
    try:
        assert cli.main() == 0
    finally:
        sys.argv = old
    assert "WOULD" in capsys.readouterr().out

    # --save writes ONLY to --output, leaving --sources byte-for-byte untouched.
    monkeypatch.setattr(fetch_sources, "fetch_pdf", lambda url: (b"%PDF-1.4 fake", url))
    sys.argv = [
        "fetch_sources.py",
        "--sources",
        str(sources),
        "--output",
        str(output),
        "--files-root",
        str(tmp_path),
        "--save",
    ]
    try:
        assert cli.main() == 0
    finally:
        sys.argv = old
    assert sources.read_text(encoding="utf-8") == sources_text
    saved = yaml.safe_load(output.read_text(encoding="utf-8"))
    assert saved[0]["Name"] == "a" and saved[0]["status"] == "fetched"
    assert "source_url" not in saved[0]

    # Passing --sources == --output is rejected.
    sys.argv = [
        "fetch_sources.py",
        "--sources",
        str(sources),
        "--output",
        str(sources),
        "--files-root",
        str(tmp_path),
        "--save",
    ]
    try:
        with pytest.raises(SystemExit):
            cli.main()
    finally:
        sys.argv = old
