"""Add n_concerns / has_concerns / n_benefits / has_benefits to extracts.parquet.

New extract runs write these columns; this fills them for units extracted
before they existed. Counts come from the stored phrase lists; units with no
payload are left as missing. Stop the referia server first, otherwise its next
Save writes the in-memory frame back without the new columns.

    python scripts/backfill_extract_counts.py [path]

Run from the study root (the default path is relative to it).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from _compute.extract import phrase_count  # noqa: E402

DEFAULT = Path("_data/corpus/extracts.parquet")


def backfill(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for kind, plural in (("concern", "concerns"), ("benefit", "benefits")):
        extracted = out[f"{kind}_payload"].map(
            lambda v: isinstance(v, str) and v.strip() != ""
        )
        n = out[f"{kind}_phrases"].map(phrase_count)
        out[f"n_{plural}"] = n.where(extracted).astype("Int64")
        out[f"has_{plural}"] = (n > 0).where(extracted).astype("boolean")
    return out


def main(path: Path) -> None:
    df = backfill(pd.read_parquet(path))
    df.to_parquet(path)
    for plural in ("concerns", "benefits"):
        has = df[f"has_{plural}"]
        print(
            f"{plural}: {int(has.sum())} with, {int((~has).sum())} without, "
            f"{int(has.isna().sum())} not extracted"
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
