"""Seed _data/corpus/embeds.parquet from an existing records.parquet pack.

02_embed keeps per-unit ``extraction_phrases`` (with vectors) in
embeds.parquet and packs records.parquet from it. Packs written before that
change hold the only copy of the vectors, so this rebuilds each unit's merged
phrase list the way the page does (``merge_phrase_lists`` over concern then
benefit phrases from extracts.parquet) and attaches the packed vector by
``phrase_id``. No embedding API calls are made.

Usage:
    .venv/bin/python scripts/seed_embeds_from_records.py [--force]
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
OUTPUT = {
    "type": "parquet",
    "filename": "embeds.parquet",
    "directory": str(CORPUS),
    "index": "unit_id",
}


def _read(details):
    frame = io.read_data(details)
    return frame[0] if isinstance(frame, tuple) else frame


def build_embeds(extracts: pd.DataFrame, records: pd.Series) -> pd.DataFrame:
    """Unit-grain frame of merged phrase lists carrying packed vectors."""
    vectors = {
        str(pid): [float(x) for x in vec]
        for pid, vec in zip(records["phrase_ids"], records["embeddings"])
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
            f"{len(unmatched)} phrases have no packed vector "
            f"(first: {unmatched[:3]}); not writing embeds.parquet."
        )
    n_phrases = sum(len(r["extraction_phrases"]) for r in rows)
    if n_phrases != len(vectors):
        raise SystemExit(
            f"extracts give {n_phrases} phrases but the pack has {len(vectors)}; "
            "not writing embeds.parquet."
        )
    return pd.DataFrame(rows).set_index("unit_id")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="overwrite embeds.parquet")
    args = parser.parse_args(argv)
    target = CORPUS / OUTPUT["filename"]
    if target.exists() and not args.force:
        print(f"{target} exists; pass --force to overwrite.", file=sys.stderr)
        return 1
    extracts = _read(
        {"type": "parquet", "filename": "extracts.parquet",
         "directory": str(CORPUS), "index": "unit_id"}
    )
    if "unit_id" in extracts.columns:
        extracts = extracts.set_index("unit_id")
    records = pd.read_parquet(
        CORPUS / "records.parquet", columns=["phrase_ids", "embeddings"]
    ).iloc[0]
    embeds = build_embeds(extracts, records)
    io.write_data(embeds, dict(OUTPUT))
    n = sum(len(x) for x in embeds["extraction_phrases"])
    print(f"wrote {target}: {len(embeds)} units, {n} embedded phrases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
