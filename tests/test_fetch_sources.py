"""Offline tests for analysis/source_fetch.py and its two entry points (CIP-0001)."""

from __future__ import annotations

from pathlib import Path

import hashlib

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
    try:
        fetch_sources.html_to_markdown(FIXTURE, scope="page")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_record_fields_edits_only_the_named_entry():
    text = "# comment\n- Name: a\n  kind: html\n  sha256: old\n\n- Name: b\n  kind: pdf\n"
    out = fetch_sources.record_fields(text, "a", {"sha256": "new", "retrieved": "2026-12-21"})
    parsed = yaml.safe_load(out)
    assert parsed[0]["sha256"] == "new" and parsed[0]["retrieved"] == "2026-12-21"
    assert parsed[1] == {"Name": "b", "kind": "pdf"}
    assert out.startswith("# comment\n")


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
    entry = {"filename": "a.pdf", "source_url": "https://example.org/a.pdf",
             "kind": "pdf", "sha256": hashlib.sha256(data).hexdigest()}
    result = fetch_sources.fetch_source(entry, tmp_path)
    assert (tmp_path / "pdfs/a.pdf").read_bytes() == data
    assert result["status"] == "fetched" and result["hash_status"] == "identical"
    assert fetch_sources.fetch_source(entry, tmp_path)["status"] == "present"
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
        filename="html/x.md", source_url="https://example.org/x", kind="html",
        html_scope=float("nan"), sha256=None, sha256_html=None, verification=None,
        root=str(tmp_path), force=False,
    )
    assert out["status"] == "fetched" and out["bytes"] == len(FIXTURE)
    assert out["hash_status"] == "unrecorded" and out["retrieved"]
    assert (tmp_path / "html/x.md").is_file()
    assert set(out) == set(fetch_source.__candidate__["spec"].outputs)


def test_command_line_wrapper_dry_run(tmp_path, capsys):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import fetch_sources as cli
    finally:
        sys.path.pop(0)
    sources = tmp_path / "s.yml"
    sources.write_text("- Name: a\n  filename: a.pdf\n  kind: pdf\n  source_url: https://example.org/a.pdf\n")
    argv = ["fetch_sources.py", "--sources", str(sources), "--files-root", str(tmp_path), "--dry-run"]
    old = sys.argv
    sys.argv = argv
    try:
        assert cli.main() == 0
    finally:
        sys.argv = old
    assert "WOULD" in capsys.readouterr().out
