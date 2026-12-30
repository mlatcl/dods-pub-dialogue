"""Which stored units still belong to the corpus after its files change (CIP-0005).

A unit identifier is a position within a report (``<Name>.pdf::cNNNN``), so it
says nothing about the text. After a report file is replaced, the same
identifier can name different text, and a stage that skips units with a result
would keep the old one. A stored unit is kept only when its report is in the
roster and the current file gives the same text under the same identifier.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping


def rename_unit(unit_id: str, renames: Mapping[str, str]) -> str:
    """The unit's identifier after its report is renamed (``old Name -> new Name``)."""
    doc, sep, position = str(unit_id).partition("::")
    stem = doc[: -len(".pdf")] if doc.endswith(".pdf") else doc
    if stem not in renames:
        return str(unit_id)
    return renames[stem] + doc[len(stem) :] + sep + position


def units_to_keep(
    stored: Mapping[str, str], current: Mapping[str, str], renames: Mapping[str, str] | None = None
) -> Dict[str, str]:
    """``{stored id: id after renaming}`` for the units that are still valid.

    ``stored`` and ``current`` map unit identifiers to text; ``current`` holds
    the units that the present files and roster give.
    """
    renames = renames or {}
    out: Dict[str, str] = {}
    for unit_id, text in stored.items():
        new_id = rename_unit(unit_id, renames)
        if current.get(new_id) == text:
            out[str(unit_id)] = new_id
    return out


def summary_by_report(
    stored: Iterable[str], keep: Mapping[str, str], current: Iterable[str], renames: Mapping[str, str]
) -> List[Dict[str, Any]]:
    """Reports with a difference: units stored, kept, dropped, and still to be processed."""
    rows: Dict[str, Dict[str, Any]] = {}

    def row(unit_id: str) -> Dict[str, Any]:
        doc = unit_id.partition("::")[0]
        return rows.setdefault(doc, {"report": doc, "stored": 0, "kept": 0, "dropped": 0, "new": 0})

    for unit_id in stored:
        r = row(rename_unit(unit_id, renames))
        r["stored"] += 1
        r["kept" if unit_id in keep else "dropped"] += 1
    kept_ids = set(keep.values())
    for unit_id in current:
        if unit_id not in kept_ids:
            row(unit_id)["new"] += 1
    renamed = {f"{new}.pdf" for new in renames.values()}
    return sorted(
        (r for r in rows.values() if r["dropped"] or r["new"] or r["report"] in renamed),
        key=lambda r: r["report"],
    )


__all__ = ["rename_unit", "units_to_keep", "summary_by_report"]
