"""Offline tests for the html path of scripts/fetch_sources.py (CIP-0001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = (ROOT / "tests/fixtures/page.html").read_bytes()

_spec = importlib.util.spec_from_file_location("fetch_sources", ROOT / "scripts/fetch_sources.py")
fetch_sources = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fetch_sources)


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
    recorded = fetch_sources.fetch_html_entry(entry, tmp_path, force=False)
    assert (tmp_path / "html/x.html").read_bytes() == FIXTURE
    assert (tmp_path / "html/x.md").read_text().startswith("---\n")
    assert recorded["sha256_html"] == __import__("hashlib").sha256(FIXTURE).hexdigest()
    assert fetch_sources.fetch_html_entry(entry, tmp_path, force=False) is None
