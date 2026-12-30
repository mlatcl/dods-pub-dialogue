#!/usr/bin/env python3
"""Segment all corpus documents into _data/corpus/chunks.yml (01_chunk offline path).

Mirrors the 00_fetch -> 01_chunk inheritance chain: reads ``sources.yml``
(00_fetch input) joined with ``corpus_metadata.yml`` (00_fetch output), derives
``segment_path``, ``reader``, and ``doc_id`` via ``_compute.segment_target``,
and runs ``_compute.segment_source`` with the knobs from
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


def load_parameters(root: Path, constants: Path | None = None, parameters: Path | None = None) -> dict:
    """The segmentation settings that ``01_chunk`` uses, with the files root."""
    merged: dict = {"root": "files"}
    for path in (
        constants or root / "_data" / "corpus" / "constants.yml",
        root / "_data" / "00_fetch" / "parameters.yml",
        parameters or root / "_data" / "01_chunk" / "parameters.yml",
    ):
        rows = _load_yaml(path)
        merged.update(rows[0] if isinstance(rows, list) else rows)
    return merged


def segment_report(src: dict, files_root: Path, params: dict) -> dict:
    """``segment_source`` for one ``sources.yml`` entry, called as ``01_chunk`` calls it."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from _compute import segment_source, segment_target

    target = segment_target(name=src["Name"], filename=src.get("filename"), kind=src.get("kind", "pdf"))
    knobs = (
        "min_chunk_words",
        "min_chunk_chars",
        "max_chunk_words",
        "on_sparse_text",
        "sentence_fallback_target_words",
        "sentence_fallback_min_paragraphs",
        "min_text_coverage",
        "filter_chrome",
    )
    return segment_source(
        path=target["segment_path"],
        reader=target["segment_reader"],
        strategy=params["chunk_strategy"],
        aspect=params["chunk_aspect"],
        root=str(files_root),
        **{k: params[k] for k in knobs if k in params},
    )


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
    from _compute import seed_corpus_metadata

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

    params = load_parameters(ROOT, constants=args.constants, parameters=args.parameters)
    if args.limit is not None:
        sources = sources[: args.limit]

    files_root = (ROOT / params["root"]).resolve()
    rows: list[dict] = []
    for i, src in enumerate(sources, start=1):
        name = src["Name"]
        seeded = seed_corpus_metadata(
            name=name,
            seed_year=src.get("seed_year"),
            seed_technology=src.get("seed_technology"),
            doc_id=meta_by_name.get(name, {}).get("doc_id"),
        )
        print(f"[{i}/{len(sources)}] {name} …", flush=True)
        segmented = segment_report(src, files_root, params)
        units = segmented.pop("units")
        print(f"  → {len(units)} units", flush=True)
        shared = {
            "Name": name,
            "filename": src.get("filename"),
            "strategy": params["chunk_strategy"],
            **seeded,
            **segmented,
        }
        rows.extend({**shared, **u, "strategy": params["chunk_strategy"]} for u in units)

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
