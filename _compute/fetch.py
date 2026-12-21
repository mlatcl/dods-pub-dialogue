"""Candidates for stages ``00_fetch`` and ``01_chunk`` (access only).

The download/conversion logic lives in ``analysis.source_fetch``, which
``scripts/fetch_sources.py`` also calls, so the stage and the command line
share one implementation. These wrappers own the Specs and the coercion of
store values (an unpopulated ``str`` column arrives as ``None`` or ``NaN``).

``year_hint`` is what the file says about its own date (PDF creation date or
page published date), shown beside the editable ``year`` so a wrong year can
be caught when the file is fetched.

``fetched`` is ``"yes"`` when the file is on disk and the row is not marked
for refresh. It is the Fetch button's target, so a present file greys the
button and Fetch all skips it; ticking ``refresh`` clears it.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from analysis import source_fetch


def _flag(value: Any) -> bool:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return False
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes")
    return bool(value)


def _entry(filename, source_url, kind, html_scope, sha256, sha256_html, verification):
    return {
        "filename": clean_str(filename),
        "source_url": clean_str(source_url),
        "kind": clean_str(kind, "pdf"),
        "html_scope": clean_str(html_scope, "main"),
        "sha256": clean_str(sha256),
        "sha256_html": clean_str(sha256_html),
        "verification": clean_str(verification),
    }


@candidate(
    "source_presence",
    Spec(
        inputs={"filename": "str", "kind": "str", "root": "str", "refresh": "bool"},
        outputs={"local_file": "str", "fetched": "str", "year_hint": "str"},
        effect="read-io",
    ),
    note="Which corpus files are already on disk; no network.",
)
def source_presence(
    filename: str, kind: str = "pdf", root: str = "files", refresh: bool = False
) -> Dict[str, Any]:
    """Return the local copy (relative to ``root``) and whether Fetch is done."""
    entry = {"filename": clean_str(filename), "kind": clean_str(kind, "pdf")}
    local = source_fetch.local_file(entry, Path(clean_str(root, "files")))
    return {
        "local_file": local,
        "fetched": "yes" if local and not _flag(refresh) else "",
        "year_hint": source_fetch.year_hint(entry, Path(clean_str(root, "files"))),
    }


@candidate(
    "seed_corpus_metadata",
    Spec(
        inputs={
            "name": "str",
            "seed_year": "int",
            "seed_technology": "str",
            "seed_technology_data_split": "str",
            "year": "int",
            "technology": "str",
            "technology_data_split": "str",
            "doc_id": "str",
        },
        outputs={
            "year": "int",
            "technology": "str",
            "technology_data_split": "str",
            "doc_id": "str",
        },
        effect="pure",
    ),
    note=(
        "Initialise editable output metadata on 00_fetch from read-only "
        "seed columns in sources.yml without overwriting saved edits."
    ),
)
def seed_corpus_metadata(
    name: str = "",
    seed_year: Any = None,
    seed_technology: str = "",
    seed_technology_data_split: str = "",
    year: Any = None,
    technology: str = "",
    technology_data_split: str = "",
    doc_id: str = "",
) -> Dict[str, Any]:
    """Populate missing output metadata fields from read-only ``sources.yml`` seeds."""
    out_year = year if not is_missing_scalar(year) else seed_year
    clean_name = clean_str(name)
    return {
        "year": int(out_year) if not is_missing_scalar(out_year) else 0,
        "technology": clean_str(technology) or clean_str(seed_technology),
        "technology_data_split": (
            clean_str(technology_data_split)
            or clean_str(seed_technology_data_split)
            or clean_str(technology)
            or clean_str(seed_technology)
        ),
        "doc_id": clean_str(doc_id) or (f"{clean_name}.pdf" if clean_name else ""),
    }


@candidate(
    "segment_target",
    Spec(
        inputs={"name": "str", "filename": "str", "kind": "str"},
        outputs={"segment_path": "str", "segment_reader": "str"},
        effect="pure",
    ),
    note="Derive 01_chunk segment path and reader from inherited 00_fetch columns.",
)
def segment_target(
    name: str, filename: str, kind: str = "pdf"
) -> Dict[str, Any]:
    """Map inherited ``00_fetch`` columns to ``document_segment`` path and reader."""
    clean_name = clean_str(name)
    clean_fn = clean_str(filename)
    clean_kind = clean_str(kind, "pdf")
    if clean_kind == "html":
        seg_path = clean_fn or f"html/{clean_name}.md"
        reader = "markdown"
    else:
        base_fn = clean_fn or f"{clean_name}.pdf"
        seg_path = base_fn if base_fn.startswith("pdfs/") else f"pdfs/{base_fn}"
        reader = "pdf"
    return {
        "segment_path": seg_path,
        "segment_reader": reader,
    }


@candidate(
    "fetch_source",
    Spec(
        inputs={
            "filename": "str",
            "source_url": "str",
            "kind": "str",
            "html_scope": "str",
            "sha256": "str",
            "sha256_html": "str",
            "verification": "str",
            "root": "str",
            "refresh": "bool",
        },
        outputs={
            "status": "str",
            "url_used": "str",
            "bytes": "int",
            "sha256_fetched": "str",
            "hash_status": "str",
            "retrieved": "str",
            "fetch_note": "str",
            "local_file": "str",
            "fetched": "str",
            "year_hint": "str",
            "refresh": "bool",
        },
        effect="external",
    ),
    note=(
        "Access only: downloads a PDF or a web page (converted to markdown) "
        "unless already present, and reports provenance. Never raises for a "
        "failed download."
    ),
)
def fetch_source(
    filename: str,
    source_url: str,
    kind: str = "pdf",
    html_scope: str = "main",
    sha256: str = "",
    sha256_html: str = "",
    verification: str = "",
    root: str = "files",
    refresh: bool = False,
) -> Dict[str, Any]:
    """Fetch one ``sources.yml`` entry under ``root``; re-download if ``refresh``."""
    entry = _entry(filename, source_url, kind, html_scope, sha256, sha256_html, verification)
    files_root = Path(clean_str(root, "files"))
    result = source_fetch.fetch_source(entry, files_root, force=_flag(refresh))
    local = source_fetch.local_file(entry, files_root)
    return {
        "status": result["status"],
        "url_used": result["url_used"],
        "bytes": int(result["bytes"]),
        "sha256_fetched": result["sha256"],
        "hash_status": result["hash_status"],
        "retrieved": result["record"].get("retrieved", ""),
        "fetch_note": result["note"],
        "local_file": local,
        "fetched": "yes" if local else "",
        "year_hint": source_fetch.year_hint(entry, files_root),
        "refresh": False,
    }
