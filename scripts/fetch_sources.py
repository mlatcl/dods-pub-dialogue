#!/usr/bin/env python3
"""Download the corpus sources listed in _data/corpus/sources.yml.

Command-line wrapper around ``analysis.source_fetch`` (the same logic runs as
the ``fetch_source`` candidate on the ``00_fetch`` stage). Access only: reads
static source provenance from ``--sources`` (``_data/corpus/sources.yml``,
never modified) and optionally writes fetch state to ``--output``
(``_data/corpus/corpus_metadata.yml``) when ``--save`` is passed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.source_fetch import fetch_source, local_file, year_hint  # noqa: E402


def _merge_output_row(
    existing: Dict[str, Any],
    entry: Dict[str, Any],
    result: Dict[str, Any],
    files_root: Path,
    pdf_dir: Path | None,
) -> Dict[str, Any]:
    """Update one output row in ``corpus_metadata.yml`` without copying input fields."""
    row: Dict[str, Any] = {"Name": entry["Name"]}
    row["doc_id"] = existing.get("doc_id") or f"{entry['Name']}.pdf"
    # sources.yml is the only place a year or label is edited (CIP-0005).
    row["year"] = entry.get("seed_year")
    row["technology"] = entry.get("seed_technology", "")
    local = local_file(entry, files_root, pdf_dir=pdf_dir)
    hint = year_hint(entry, files_root, pdf_dir=pdf_dir)
    if hint:
        row["year_hint"] = hint
    row["status"] = result["status"]
    if result["url_used"]:
        row["url_used"] = result["url_used"]
    elif existing.get("url_used"):
        row["url_used"] = existing["url_used"]
    if result["bytes"]:
        row["bytes"] = int(result["bytes"])
    if result["sha256"]:
        row["sha256_fetched"] = result["sha256"]
    if result["hash_status"]:
        row["hash_status"] = result["hash_status"]
    retrieved = result.get("record", {}).get("retrieved") or existing.get("retrieved")
    if retrieved:
        row["retrieved"] = str(retrieved)
    if result["note"]:
        row["fetch_note"] = result["note"]
    if local:
        row["local_file"] = local
        row["fetched"] = "yes"
    if existing.get("fetch_notes"):
        row["fetch_notes"] = existing["fetch_notes"]
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--sources",
        type=Path,
        default=ROOT / "_data/corpus/sources.yml",
        help="read-only input store of corpus URLs and reference hashes",
    )
    ap.add_argument(
        "--output",
        type=Path,
        default=ROOT / "_data/corpus/corpus_metadata.yml",
        help="output store updated when --save is passed (must differ from --sources)",
    )
    ap.add_argument(
        "--save",
        action="store_true",
        help="write fetch state to --output (_data/corpus/corpus_metadata.yml)",
    )
    ap.add_argument(
        "--files-root",
        type=Path,
        default=ROOT / "files",
        help="root for downloads; pdfs go in <root>/pdfs, html entries in <root>/html",
    )
    ap.add_argument("--dest", type=Path, help="override the pdf directory")
    ap.add_argument("--only", nargs="*", help="restrict to these filenames or Names")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    ap.add_argument("--dry-run", action="store_true", help="list what would be fetched")
    args = ap.parse_args()

    if args.save and args.sources.resolve() == args.output.resolve():
        ap.error("--output must be a distinct store from --sources (never write to input).")

    all_entries: List[Dict[str, Any]] = yaml.safe_load(args.sources.read_text(encoding="utf-8")) or []
    entries = all_entries
    if args.only:
        wanted = set(args.only)
        entries = [e for e in all_entries if e["filename"] in wanted or e["Name"] in wanted]

    existing_rows: List[Dict[str, Any]] = (
        yaml.safe_load(args.output.read_text(encoding="utf-8")) or []
        if args.output.exists()
        else []
    )
    by_name: Dict[str, Dict[str, Any]] = {str(r["Name"]): dict(r) for r in existing_rows if r.get("Name")}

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
        if args.save and not args.dry_run:
            by_name[entry["Name"]] = _merge_output_row(
                by_name.get(entry["Name"], {}),
                entry,
                result,
                args.files_root,
                args.dest,
            )

    if args.save and not args.dry_run:
        # Year and label are copied for every report, not only those fetched, and a
        # report that has left sources.yml leaves the output store.
        for e in all_entries:
            if e["Name"] in by_name:
                by_name[e["Name"]]["year"] = e.get("seed_year")
                by_name[e["Name"]]["technology"] = e.get("seed_technology", "")
        roster = {e["Name"] for e in all_entries}
        ordered_names = [r["Name"] for r in existing_rows if r.get("Name") in roster]
        seen = set(ordered_names)
        for e in all_entries:
            if e["Name"] in by_name and e["Name"] not in seen:
                ordered_names.append(e["Name"])
                seen.add(e["Name"])
        out_rows = [by_name[n] for n in ordered_names]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            yaml.safe_dump(out_rows, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
    print(counts)
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
