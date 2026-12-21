"""Candidates for stage ``00_fetch`` (access only).

The logic lives in ``analysis.source_fetch``, which ``scripts/fetch_sources.py``
also calls, so the stage and the command line share one implementation. These
wrappers own the Specs and the coercion of store values (an unpopulated
``str`` column arrives as ``None`` or ``NaN``).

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

from _compute._candidate import Spec, candidate, clean_str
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
            "note": "str",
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
        "note": result["note"],
        "local_file": local,
        "fetched": "yes" if local else "",
        "year_hint": source_fetch.year_hint(entry, files_root),
        "refresh": False,
    }
