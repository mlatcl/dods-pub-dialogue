"""Migrate a legacy packed store into _embed_cache.parquet and phrases.parquet.

02_embed keeps per-unit ``extraction_phrases`` (with vectors) in
``_data/02_embed/_embed_cache.parquet`` and explodes complete phrase vectors to
``_data/corpus/phrases.parquet``. Checkouts from before CIP-0028 may hold the
only copy of vectors in an archived legacy pack file passed via ``--legacy-pack``.
This helper rebuilds each unit's merged phrase list from ``extracts.parquet``
and writes both ``_embed_cache.parquet`` and ``phrases.parquet`` without making
embedding API calls.

Usage:
    .venv/bin/python scripts/seed_embeds_from_records.py --legacy-pack <path> [--force]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from lynguine.access import io
from vongole.functions.phrases import merge_phrase_lists

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "_data" / "corpus"
CACHE_OUTPUT = {
    "type": "parquet",
    "filename": "_embed_cache.parquet",
    "directory": str(ROOT / "_data" / "02_embed"),
    "index": "unit_id",
}
PHRASES_OUTPUT = {
    "type": "parquet",
    "filename": "phrases.parquet",
    "directory": str(CORPUS),
    "index": "phrase_id",
}


def _read(details):
    frame = io.read_data(details)
    return frame[0] if isinstance(frame, tuple) else frame


def build_embeds(extracts: pd.DataFrame, legacy_pack: pd.Series) -> pd.DataFrame:
    """Unit-grain frame of merged phrase lists carrying pre-computed vectors."""
    vectors = {
        str(pid): [float(x) for x in vec]
        for pid, vec in zip(legacy_pack["phrase_ids"], legacy_pack["embeddings"])
    }
    rows = []
    unmatched = []
    for unit_id, row in extracts.iterrows():
        merged = merge_phrase_lists(
            concern_phrases=row["concern_phrases"],
            benefit_phrases=row["benefit_phrases"],
        )
        for item in merged:
            vec = vectors.get(str(item.get("phrase_id")))
            if vec is None:
                unmatched.append(item.get("phrase_id"))
            else:
                item["embedding"] = vec
        rows.append({"unit_id": unit_id, "extraction_phrases": merged})
    if unmatched:
        raise SystemExit(
            f"{len(unmatched)} phrases have no pre-computed vector "
            f"(first: {unmatched[:3]}); aborting migration."
        )
    return pd.DataFrame(rows).set_index("unit_id")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--legacy-pack", type=Path, required=True, help="path to legacy packed parquet")
    parser.add_argument("--force", action="store_true", help="overwrite _embed_cache.parquet and phrases.parquet")
    args = parser.parse_args(argv)
    cache_target = Path(CACHE_OUTPUT["directory"]) / CACHE_OUTPUT["filename"]
    phrases_target = Path(PHRASES_OUTPUT["directory"]) / PHRASES_OUTPUT["filename"]
    for target in (cache_target, phrases_target):
        if target.exists() and not args.force:
            print(f"{target} exists; pass --force to overwrite.", file=sys.stderr)
            return 1
    chunks = _read({"type": "yaml", "filename": "chunks.yml", "directory": str(CORPUS), "index": "unit_id"})
    if "unit_id" in chunks.columns:
        chunks = chunks.set_index("unit_id")
    extracts = _read({"type": "parquet", "filename": "extracts.parquet", "directory": str(CORPUS), "index": "unit_id"})
    if "unit_id" in extracts.columns:
        extracts = extracts.set_index("unit_id")
    legacy_pack = pd.read_parquet(args.legacy_pack, columns=["phrase_ids", "embeddings"]).iloc[0]
    embeds = build_embeds(extracts, legacy_pack)
    cache_target.parent.mkdir(parents=True, exist_ok=True)
    io.write_data(embeds.reset_index(), dict(CACHE_OUTPUT))
    joined = chunks.join(embeds, how="inner").reset_index()
    tall = io.explode_list_field(
        joined,
        field="extraction_phrases",
        index="phrase_id",
        inherit=["unit_id", "doc_id", "Name", "filename", "technology", "technology_data_split", "year"],
        drop_incomplete=True,
    )
    io.write_data(tall, dict(PHRASES_OUTPUT))
    print(f"wrote {cache_target} ({len(embeds)} units) and {phrases_target} ({len(tall)} phrases)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
