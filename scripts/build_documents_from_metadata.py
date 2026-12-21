#!/usr/bin/env python3
"""Build _data/corpus/documents.yml from corpus_metadata.yml and sources.yml.

``corpus_metadata.yml`` (edited on the 00_fetch page) gives each document's
Name, technology and year; ``doc_id`` is ``<Name>.pdf``. Documents
whose ``sources.yml`` entry has ``kind: html`` (CIP-0001) are read from the
converted markdown instead of a PDF, so they get that entry's ``filename`` and
``reader: markdown``. Their ``doc_id`` is still ``<Name>.pdf``, so joins on
``doc_id`` are unchanged.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml


def load_sources(path: Path) -> dict[str, dict]:
    """Map document Name to its sources.yml entry (empty when there is no file)."""
    if not path.is_file():
        return {}
    return {e["Name"]: e for e in yaml.safe_load(path.read_text())}


def document_location(name: str, sources: dict[str, dict]) -> tuple[str, str]:
    """Return (filename relative to files/, reader) for a document."""
    entry = sources.get(name, {})
    if entry.get("kind") == "html":
        return entry["filename"], "markdown"
    return f"pdfs/{name}.pdf", "pdf"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--metadata",
        type=Path,
        default=Path("_data/corpus/corpus_metadata.yml"),
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=Path("_data/corpus/documents.yml"),
    )
    ap.add_argument(
        "--sources",
        type=Path,
        default=Path("_data/corpus/sources.yml"),
    )
    ap.add_argument("--also-example", action="store_true")
    args = ap.parse_args()

    sources = load_sources(args.sources)
    rows = yaml.safe_load(args.metadata.read_text())

    lines = [
        "# Generated from corpus_metadata.yml. filename relative to files/.",
        "",
    ]
    n = 0
    for r in rows:
        name = r["Name"]
        fn = f"{name}.pdf"
        year_i = int(r["year"]) if r.get("year") is not None else None
        tech = r.get("technology")
        location, reader = document_location(name, sources)
        lines.extend(
            [
                f"- Name: {name}",
                f"  title: {name}",
                f"  filename: {location}",
                f"  reader: {reader}",
                "  strategy: pub_dialogue.v1",
                f"  year: {year_i}",
                f"  technology: {tech}",
                f"  doc_id: {fn}",
                "",
            ]
        )
        n += 1

    text = "\n".join(lines)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text)
    if args.also_example:
        example = args.out.with_name("documents.example.yml")
        example.write_text(text)
    print(f"wrote {n} documents → {args.out}")


if __name__ == "__main__":
    main()
