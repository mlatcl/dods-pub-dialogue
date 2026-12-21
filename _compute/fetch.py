"""Candidate: fetch one corpus source (stage ``00_fetch``, access only).

The logic lives in ``analysis.source_fetch``, which ``scripts/fetch_sources.py``
also calls, so the stage and the command line share one implementation. This
wrapper owns the Spec and the coercion of store values (an unpopulated ``str``
column arrives as ``None`` or ``NaN``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from _compute._candidate import Spec, candidate, clean_str
from analysis import source_fetch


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
            "force": "bool",
        },
        outputs={
            "status": "str",
            "url_used": "str",
            "bytes": "int",
            "sha256_fetched": "str",
            "hash_status": "str",
            "retrieved": "str",
            "note": "str",
        },
        effect="external",
    ),
    note=(
        "Access only: downloads a PDF or a web page (converted to markdown) "
        "and reports provenance. Never raises for a failed download."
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
    force: bool = False,
) -> Dict[str, Any]:
    """Fetch one ``sources.yml`` entry under ``root`` and return its fetch log row."""
    entry = {
        "filename": clean_str(filename),
        "source_url": clean_str(source_url),
        "kind": clean_str(kind, "pdf"),
        "html_scope": clean_str(html_scope, "main"),
        "sha256": clean_str(sha256),
        "sha256_html": clean_str(sha256_html),
        "verification": clean_str(verification),
    }
    result = source_fetch.fetch_source(entry, Path(clean_str(root, "files")), force=bool(force))
    return {
        "status": result["status"],
        "url_used": result["url_used"],
        "bytes": int(result["bytes"]),
        "sha256_fetched": result["sha256"],
        "hash_status": result["hash_status"],
        "retrieved": result["record"].get("retrieved", ""),
        "note": result["note"],
    }
