#!/usr/bin/env python3
"""Segment all corpus documents into _data/corpus/chunks.yml (01_chunk offline path).

Mirrors the 00_fetch -> 01_chunk inheritance chain: reads ``sources.yml``
(00_fetch input) joined with ``corpus_metadata.yml`` (00_fetch output), derives
``segment_path``, ``reader``, and ``doc_id`` via ``_compute.segment_target``,
and runs ``lynguine.access.documents.document_segment`` with the knobs from
``_data/01_chunk/parameters.yml`` and ``_data/corpus/constants.yml``.

Run from the study root with the project venv::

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
        "--sources",
        type=Path,
        default=ROOT / "_data" / "corpus" / "sources.yml",
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        default=ROOT / "_data" / "corpus" / "corpus_metadata.yml",
    )
    parser.add_argument(
        "--constants",
        type=Path,
        default=ROOT / "_data" / "corpus" / "constants.yml",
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

    if args.sources.resolve() == args.out.resolve():
        raise SystemExit("--sources and --out must be distinct files")

    sys.path.insert(0, str(ROOT))
    from _compute import seed_corpus_metadata, segment_target
    from lynguine.access.documents import document_segment

    sources = _load_yaml(args.sources)
    if not isinstance(sources, list):
        raise SystemExit(f"Expected list in {args.sources}")

    meta_by_name: dict[str, dict] = {}
    if args.metadata.is_file():
        meta_rows = _load_yaml(args.metadata) or []
        if not isinstance(meta_rows, list):
            raise SystemExit(f"Expected list in {args.metadata}")
        meta_by_name = {
            r["Name"]: dict(r) for r in meta_rows if isinstance(r, dict) and r.get("Name")
        }

    constants_rows = _load_yaml(args.constants)
    constants = dict(constants_rows[0]) if isinstance(constants_rows, list) else dict(constants_rows)
    params_rows = _load_yaml(args.parameters)
    params = dict(params_rows[0]) if isinstance(params_rows, list) else dict(params_rows)

    constants.pop("index", None)
    params.pop("index", None)
    root = constants.get("root", "files")
    aspect = constants.get("aspect", "body_chunks")
    strategy = params.pop("strategy", "pub_dialogue.v1")
    on_sparse = params.pop("on_sparse_text", "warn")

    if args.limit is not None:
        sources = sources[: args.limit]

    files_root = (ROOT / root).resolve()
    rows: list[dict] = []
    inherit_keys = (
        "Name",
        "filename",
        "strategy",
        "year",
        "technology",
        "technology_data_split",
        "doc_id",
    )

    for i, src in enumerate(sources, start=1):
        name = src["Name"]
        meta = meta_by_name.get(name, {})
        seeded = seed_corpus_metadata(
            name=name,
            seed_year=src.get("seed_year"),
            seed_technology=src.get("seed_technology"),
            seed_technology_data_split=src.get("seed_technology_data_split"),
            year=meta.get("year"),
            technology=meta.get("technology"),
            technology_data_split=meta.get("technology_data_split"),
            doc_id=meta.get("doc_id"),
        )
        target = segment_target(
            name=name,
            filename=src.get("filename"),
            kind=src.get("kind", "pdf"),
        )
        doc = {
            "Name": name,
            "filename": src.get("filename"),
            "strategy": strategy,
            **seeded,
            **target,
        }
        print(f"[{i}/{len(sources)}] {name} ({doc['segment_reader']}: {doc['segment_path']}) …", flush=True)
        units = document_segment(
            doc["segment_path"],
            strategy=strategy,
            aspect=aspect,
            reader=doc["segment_reader"],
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
            row["strategy"] = strategy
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
