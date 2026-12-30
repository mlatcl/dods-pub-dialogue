"""Compare the review spreadsheet with ``sources.yml`` (CIP-0005, section 2).

``sources.yml`` is the only place a label or year is edited. The spreadsheet has
three columns, filename, technology and year, and is checked, not maintained.
"""

from __future__ import annotations

from pathlib import PurePath
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

COLUMNS = ("filename", "technology", "year")


def _name(filename: Any) -> str:
    text = PurePath(str(filename).strip()).name
    return text.rsplit(".", 1)[0] if text.lower().endswith((".pdf", ".md", ".html")) else text


def _year(value: Any) -> Any:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return value


def sheet_rows(sources: Iterable[Mapping[str, Any]]) -> List[Tuple[str, str, int]]:
    """The spreadsheet's rows as ``sources.yml`` gives them."""
    return [(f"{s['Name']}.pdf", s["seed_technology"], int(s["seed_year"])) for s in sources]


def compare_sheet(sheet: Sequence[Sequence[Any]], sources: Iterable[Mapping[str, Any]]) -> List[str]:
    """Every difference between the sheet's rows and ``sources.yml``; empty when they agree."""
    expected: Dict[str, Tuple[str, int]] = {
        _name(f): (t, y) for f, t, y in sheet_rows(sources)
    }
    problems: List[str] = []
    seen: set = set()
    for filename, technology, year in sheet:
        name = _name(filename)
        if name in seen:
            problems.append(f"{name}: appears more than once in the spreadsheet")
            continue
        seen.add(name)
        if name not in expected:
            problems.append(f"{name}: not in sources.yml")
            continue
        label, expected_year = expected[name]
        found = "" if technology is None else str(technology).strip()
        if found != label:
            problems.append(f"{name}: technology is {found!r}, sources.yml has {label!r}")
        if _year(year) != expected_year:
            problems.append(f"{name}: year is {year!r}, sources.yml has {expected_year}")
    problems += [f"{name}: missing from the spreadsheet" for name in expected if name not in seen]
    return problems


__all__ = ["COLUMNS", "sheet_rows", "compare_sheet"]
