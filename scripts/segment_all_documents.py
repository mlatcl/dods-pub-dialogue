#!/usr/bin/env python3
"""Segment all roster PDFs into _data/corpus/chunks.yml (01_chunk offline path).

Uses lynguine document_segment / pub_dialogue.v1 with the same knobs as
_data/01_chunk/parameters.yml. Run from the study root with the project venv::

    .venv/bin/python scripts/segment_all_documents.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load_yaml(path: Path):
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--documents",
        type=Path,
        default=ROOT / "_data" / "corpus" / "documents.yml",
    )
    parser.add_argument(
        "--parameters",
        type=Path,
        default=ROOT / "_data" / "01_chunk" / "parameters.yml",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "_data" / "corpus" / "chunks.yml",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Segment only the first N documents (smoke).",
    )
    args = parser.parse_args()

    sys.path.insert(0, str(ROOT))
    from lynguine.access.documents import document_segment

    docs = _load_yaml(args.documents)
    if not isinstance(docs, list):
        raise SystemExit(f"Expected list in {args.documents}")

    params_rows = _load_yaml(args.parameters)
    if isinstance(params_rows, list):
        params = dict(params_rows[0])
    elif isinstance(params_rows, dict):
        params = dict(params_rows)
    else:
        raise SystemExit(f"Unexpected parameters shape in {args.parameters}")

    params.pop("index", None)
    root = params.pop("root", "files")
    strategy = params.pop("strategy", "pub_dialogue.v1")
    aspect = params.pop("aspect", "body_chunks")
    reader = params.pop("reader", "pdf")
    on_sparse = params.pop("on_sparse_text", "warn")

    if args.limit is not None:
        docs = docs[: args.limit]

    files_root = (ROOT / root).resolve()
    rows: list[dict] = []
    inherit_keys = (
        "Name",
        "filename",
        "reader",
        "strategy",
        "year",
        "technology",
        "doc_id",
    )

    for i, doc in enumerate(docs, start=1):
        name = doc.get("Name") or doc.get("doc_id") or doc.get("filename")
        filename = doc["filename"]
        print(f"[{i}/{len(docs)}] {name} …", flush=True)
        units = document_segment(
            filename,
            strategy=doc.get("strategy") or strategy,
            aspect=aspect,
            reader=doc.get("reader") or reader,
            root=str(files_root),
            on_sparse_text=on_sparse,
            **{
                k: v
                for k, v in params.items()
                if k
                in {
                    "min_chunk_words",
                    "min_chunk_chars",
                    "max_chunk_words",
                    "sentence_fallback_target_words",
                    "sentence_fallback_min_paragraphs",
                    "min_text_coverage",
                    "filter_chrome",
                }
            },
        )
        print(f"  → {len(units)} units", flush=True)
        for u in units:
            row = {k: doc.get(k) for k in inherit_keys}
            row.update(u)
            # Prefer roster reader/strategy on the exploded row
            row["reader"] = doc.get("reader") or reader
            row["strategy"] = doc.get("strategy") or strategy
            rows.append(row)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        yaml.safe_dump(
            rows,
            f,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )

    print(f"Wrote {len(rows)} chunks → {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
