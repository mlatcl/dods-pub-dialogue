#!/usr/bin/env python3
"""Compare the printed-PDF and HTML-markdown routes for the web-published reports.

Assess only: describes the two representations of the same pages, with no
reference to any analysis question (CIP-0001). For each ``kind: html`` entry
it reports, for the printed PDF, the markdown with ``html_scope: main`` and
the markdown with ``html_scope: body``:

* words in the source text,
* chunks produced by the corpus segmentation parameters,
* share of text lines that repeat three or more times (running headers,
  footers, menus), after digits are normalised,
* share of chunks containing a URL or a cookie or navigation phrase.

Needs the raw pages in ``files/html/`` (run ``fetch_sources.py``) and the
printed PDFs in ``--pdf-root``.
"""

from __future__ import annotations

import argparse
import collections
import importlib.util
import re
import warnings
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHROME = re.compile(r"https?://|cookie|skip to main|print this page|navigation menu", re.I)


def _fetch_sources():
    spec = importlib.util.spec_from_file_location("fetch_sources", ROOT / "scripts/fetch_sources.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def repeated_line_share(lines: list[str], minimum: int = 3) -> float:
    norm = [re.sub(r"\d+", "0", ln.strip().lower()) for ln in lines if len(ln.strip()) > 3]
    if not norm:
        return 0.0
    counts = collections.Counter(norm)
    return sum(1 for ln in norm if counts[ln] >= minimum) / len(norm)


def pdf_text(path: Path) -> str:
    import pymupdf

    return "\n".join(page.get_text() for page in pymupdf.open(path))


def chunks_for(path: Path, reader: str, params: dict) -> list[dict]:
    from lynguine.access.documents.segment import document_segment

    keep = (
        "strategy", "aspect", "on_sparse_text", "min_chunk_words", "min_chunk_chars",
        "max_chunk_words", "sentence_fallback_target_words",
        "sentence_fallback_min_paragraphs", "min_text_coverage",
    )
    return document_segment(
        path.name, reader=reader, root=str(path.parent), **{k: params[k] for k in keep}
    )


def describe(text: str, chunks: list[dict]) -> dict:
    return {
        "words": len(text.split()),
        "chunks": len(chunks),
        "repeated_line_share": round(repeated_line_share(text.splitlines()), 3),
        "chunk_chrome_share": round(
            sum(1 for c in chunks if CHROME.search(c["text"])) / max(len(chunks), 1), 3
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sources", type=Path, default=ROOT / "_data/corpus/sources.yml")
    ap.add_argument("--params", type=Path, default=ROOT / "_data/01_chunk/parameters.yml")
    ap.add_argument("--html-root", type=Path, default=ROOT / "files")
    ap.add_argument("--pdf-root", type=Path, default=ROOT / "files/pdfs")
    ap.add_argument("--out", type=Path, help="also write the table as YAML")
    args = ap.parse_args()
    warnings.simplefilter("ignore")

    fs = _fetch_sources()
    params = yaml.safe_load(args.params.read_text())[0]
    rows = []
    for entry in yaml.safe_load(args.sources.read_text()):
        if entry["kind"] != "html":
            continue
        name = entry["Name"]
        raw = (args.html_root / entry["filename"]).with_suffix(".html").read_bytes()
        row = {"Name": name}
        pdf = args.pdf_root / f"{name}.pdf"
        if pdf.is_file():
            row["print_pdf"] = describe(pdf_text(pdf), chunks_for(pdf, "pdf", params))
        for scope in ("main", "body"):
            md = fs.html_to_markdown(raw, scope=scope)
            tmp = ROOT / f".compare_{scope}_{name}.md"
            try:
                tmp.write_text(md, encoding="utf-8")
                row[f"html_{scope}"] = describe(md, chunks_for(tmp, "markdown", params))
            finally:
                tmp.unlink(missing_ok=True)
        rows.append(row)

    routes = ("print_pdf", "html_main", "html_body")
    print(f"{'document':44s}" + "".join(f"{r:>34s}" for r in routes))
    print(f"{'':44s}" + "".join(f"{'words chunks repeat% chrome%':>34s}" for _ in routes))
    for row in rows:
        cells = []
        for r in routes:
            d = row.get(r)
            cells.append(
                f"{d['words']:6d} {d['chunks']:5d} {100*d['repeated_line_share']:6.1f} {100*d['chunk_chrome_share']:7.1f}".rjust(34)
                if d else "-".rjust(34)
            )
        print(f"{row['Name'][:43]:44s}" + "".join(cells))
    if args.out:
        args.out.write_text(yaml.safe_dump(rows, sort_keys=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
