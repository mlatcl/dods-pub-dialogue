#!/usr/bin/env python3
"""Download the corpus sources listed in _data/corpus/sources.yml.

Command-line wrapper around ``analysis.source_fetch`` (the same logic runs as
the ``fetch_source`` candidate on the ``00_fetch`` stage). Access only: it
fetches bytes and records what it did. See ``analysis/source_fetch.py`` for
what is fetched, converted and verified.

``--record`` writes ``retrieved``, ``sha256_html`` and ``sha256`` back into
``sources.yml`` for html entries.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.source_fetch import fetch_source, record_fields  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sources", type=Path, default=ROOT / "_data/corpus/sources.yml")
    ap.add_argument(
        "--files-root",
        type=Path,
        default=ROOT / "files",
        help="root for downloads; pdfs go in <root>/pdfs, html entries in <root>/html",
    )
    ap.add_argument("--dest", type=Path, help="override the pdf directory")
    ap.add_argument("--record", action="store_true", help="write html hashes back to sources.yml")
    ap.add_argument("--only", nargs="*", help="restrict to these filenames or Names")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    ap.add_argument("--dry-run", action="store_true", help="list what would be fetched")
    args = ap.parse_args()

    sources_text = args.sources.read_text()
    entries = yaml.safe_load(sources_text)
    if args.only:
        wanted = set(args.only)
        entries = [e for e in entries if e["filename"] in wanted or e["Name"] in wanted]

    labels = {
        "fetched": "FETCH", "present": "OK", "would_fetch": "WOULD",
        "skipped": "SKIP", "failed": "FAIL",
    }
    counts = {"fetched": 0, "present": 0, "skipped": 0, "failed": 0, "hash_differs": 0}
    for entry in entries:
        result = fetch_source(
            entry, args.files_root, pdf_dir=args.dest, force=args.force, dry_run=args.dry_run
        )
        status = result["status"]
        detail = f"{entry['filename']}: {result['note']}"
        if result["url_used"]:
            detail += f" ({result['url_used']})"
        print(f"{labels[status]:6s} {detail}", file=sys.stderr if status == "failed" else sys.stdout)
        if status in counts:
            counts[status] += 1
        if result["hash_status"] == "differs":
            counts["hash_differs"] += 1
        if args.record and result["record"]:
            sources_text = record_fields(sources_text, entry["Name"], result["record"])
    if args.record and not args.dry_run:
        args.sources.write_text(sources_text)
    print(counts)
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
