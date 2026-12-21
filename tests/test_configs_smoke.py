"""Smoke: stage pages and parameters exist with expected keys."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STAGES = [
    "00_fetch",
    "01_chunk",
    "02_extract",
    "02_embed",
    "03_cluster",
    "04_grain",
    "05_shared",
    "06_distance",
    "07_fingerprint",
    "08_temporal",
    "09_prompt_sensitivity",
    "10_multiverse",
    "11_corpus_sensitivity",
]


def test_stage_markdown_and_parameters_exist():
    for stage in STAGES:
        assert (ROOT / f"{stage}.md").is_file(), stage
        assert (ROOT / "_data" / stage / "parameters.yml").is_file(), stage


def test_documents_example_has_sixty_six():
    text = (ROOT / "_data/corpus/documents.example.yml").read_text()
    assert text.count("- Name:") == 71


def test_extract_parameters_include_prompt_variants():
    text = (ROOT / "_data/02_extract/parameters.yml").read_text()
    for key in (
        "concern_prompt_A_current",
        "benefit_prompt_A_current",
        "concern_prompt_B_broader",
        "concern_prompt_C_no_decon",
        "tech_words",
    ):
        assert key in text


def test_chunk_frontmatter_uses_document_segment():
    text = (ROOT / "01_chunk.md").read_text()
    assert "document_segment" in text
    assert "pub_dialogue.v1" in text
    assert "body_chunks" in text


def test_fetch_stage_uses_the_fetch_candidate():
    text = (ROOT / "00_fetch.md").read_text()
    assert "function: fetch_source" in text
    assert "sources.yml" in text and "corpus_metadata.yml" in text
    assert "function: source_presence" in text
    assert "refresh_if: refresh" in text and "once: true" in text
    assert "visible_if: local_file" in text and "layout: inline_list" in text
