#!/usr/bin/env python3
"""Check a review spreadsheet against ``sources.yml``, or export one from it (CIP-0005).

The sheet has the columns filename, technology and year. The check lists every
missing or extra report and every different label or year, and exits with 1 if
there are any. It never writes ``sources.yml``: make agreed changes there. ::

    .venv/bin/python scripts/check_metadata_sheet.py check review.xlsx
    .venv/bin/python scripts/check_metadata_sheet.py export review.xlsx
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, List

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.metadata_sheet import COLUMNS, compare_sheet, sheet_rows  # noqa: E402


def read_sheet(path: Path) -> List[List[Any]]:
    """The first worksheet's rows, in the order of ``COLUMNS``."""
    rows = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True)
    header = [str(c).strip().lower() if c is not None else "" for c in next(rows, ())]
    absent = [c for c in COLUMNS if c not in header]
    if absent:
        raise SystemExit(f"{path}: no column called {', '.join(absent)} (found: {', '.join(header) or 'none'})")
    at = [header.index(c) for c in COLUMNS]
    return [[row[i] for i in at] for row in rows if any(c is not None for c in row)]


def write_sheet(path: Path, rows: List[Any]) -> None:
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(list(COLUMNS))
    for row in rows:
        sheet.append(list(row))
    book.save(path)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("check", "export"))
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--sources", type=Path, default=ROOT / "_data/corpus/sources.yml")
    args = parser.parse_args(argv)
    sources = yaml.safe_load(args.sources.read_text(encoding="utf-8"))

    if args.action == "export":
        if args.sheet.exists():
            raise SystemExit(f"{args.sheet} already exists.")
        write_sheet(args.sheet, sheet_rows(sources))
        print(f"Wrote {len(sources)} reports to {args.sheet}.")
        return 0

    problems = compare_sheet(read_sheet(args.sheet), sources)
    for p in problems:
        print(p)
    print(f"{len(problems)} difference(s) from sources.yml." if problems else f"All {len(sources)} reports agree with sources.yml.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
