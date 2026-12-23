"""Migrate _data/02_embed/_embed_cache.parquet to embedded_phrases (CIP-0002).

Aligns each unit's cached vectors in ``_embed_cache.parquet`` with the current
``concern_phrases`` and ``benefit_phrases`` in ``_data/corpus/extracts.parquet``.
Existing vectors are copied onto ``embedded_phrases`` wherever phrase text is
unchanged, removed phrases are dropped, and units with new or unembedded
phrases are marked ``refresh_embed = True`` for **Embed all** on ``02_embed``.

    python scripts/migrate_embed_cache.py          # report only
    python scripts/migrate_embed_cache.py --write  # back up, then rewrite
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY))

from analysis.embed_sync import migrate_embed_cache_frame  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=STUDY, help="study root")
    parser.add_argument(
        "--write",
        action="store_true",
        help="rewrite _embed_cache.parquet after creating a timestamped backup",
    )
    args = parser.parse_args(argv)

    extracts_path = args.root / "_data" / "corpus" / "extracts.parquet"
    cache_path = args.root / "_data" / "02_embed" / "_embed_cache.parquet"
    if not extracts_path.exists():
        print(f"{extracts_path} does not exist; nothing to migrate.", file=sys.stderr)
        return 1
    if not cache_path.exists():
        print(f"{cache_path} does not exist; nothing to migrate.")
        return 0

    extracts = pd.read_parquet(extracts_path)
    cache = pd.read_parquet(cache_path)
    migrated, report = migrate_embed_cache_frame(extracts, cache)

    print(
        f"{report['units']} units inspected: "
        f"{report['vectors_reused']} vectors reused, "
        f"{report['phrases_needing_embed']} phrases need embedding "
        f"({report['units_out_of_date']} units out of date)."
    )
    if report["legacy_column_migrated"]:
        print("Migrating legacy column 'extraction_phrases' -> 'embedded_phrases'.")

    if not args.write:
        print("Report only; nothing written. Use --write to apply.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = cache_path.with_name(f"_embed_cache.before-migrate-{stamp}.parquet")
    shutil.copy2(cache_path, backup)
    tmp = cache_path.with_name(f".{cache_path.name}.tmp")
    migrated.to_parquet(tmp, index=False)
    os.replace(tmp, cache_path)
    print(f"Wrote {cache_path}\nBackup {backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
