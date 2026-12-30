"""Candidates for stages ``00_fetch`` and ``01_chunk`` (access only).

The download/conversion logic lives in ``analysis.source_fetch``, which
``scripts/fetch_sources.py`` also calls, so the stage and the command line
share one implementation. These wrappers own the Specs and the coercion of
store values (an unpopulated ``str`` column arrives as ``None`` or ``NaN``).

``year_hint`` is what the file says about its own date (PDF creation date or
page published date), shown beside ``year`` so a wrong year in ``sources.yml``
can be caught when the file is fetched.

``fetched`` is ``"yes"`` when the file is on disk and the row is not marked
for refresh. It is the Fetch button's target, so a present file greys the
button and Fetch all skips it; ticking ``refresh`` clears it.
"""

from __future__ import annotations

import hashlib
import math
from functools import lru_cache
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
            "doc_id": "str",
        },
        outputs={"year": "int", "technology": "str", "doc_id": "str"},
        effect="pure",
    ),
    note=(
        "CIP-0005: copy the year and technology label from sources.yml, the only "
        "place they are edited. A value already in the output store never wins."
    ),
)
def seed_corpus_metadata(
    name: str = "",
    seed_year: Any = None,
    seed_technology: str = "",
    doc_id: str = "",
) -> Dict[str, Any]:
    """Year, label and ``doc_id`` of one report, from its ``sources.yml`` entry."""
    clean_name = clean_str(name)
    label = clean_str(seed_technology)
    if is_missing_scalar(seed_year) or not label:
        raise ValueError(f"sources.yml gives no year or technology for {clean_name!r}.")
    return {
        "year": int(seed_year),
        "technology": label,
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


@lru_cache(maxsize=512)
def _sha256(path: str, mtime_ns: int, size: int) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def file_sha256(path: Path) -> str:
    """SHA-256 of a file, or ``""`` when it is absent. Unchanged files are read once."""
    if not path.is_file():
        return ""
    stat = path.stat()
    return _sha256(str(path.resolve()), stat.st_mtime_ns, stat.st_size)


@candidate(
    "segment_source",
    Spec(
        inputs={
            "path": "str",
            "reader": "str",
            "strategy": "str",
            "aspect": "str",
            "root": "str",
            "min_chunk_words": "int",
            "min_chunk_chars": "int",
            "max_chunk_words": "int",
            "on_sparse_text": "str",
            "sentence_fallback_target_words": "int",
            "sentence_fallback_min_paragraphs": "int",
            "min_text_coverage": "float",
            "filter_chrome": "bool",
        },
        outputs={"units": "sequence", "source_sha256": "str", "source_current": "bool"},
        effect="read-io",
    ),
    note=(
        "CIP-0005: lynguine document_segment, with the hash of the file the units "
        "were read from."
    ),
)
def segment_source(
    path: str,
    reader: str = "pdf",
    strategy: str = "pub_dialogue.v1",
    aspect: str = "body_chunks",
    root: str = "files",
    min_chunk_words: int = 40,
    min_chunk_chars: int = 80,
    max_chunk_words: int = 500,
    on_sparse_text: str = "warn",
    sentence_fallback_target_words: int = 300,
    sentence_fallback_min_paragraphs: int = 3,
    min_text_coverage: float = 0.5,
    filter_chrome: bool = False,
) -> Dict[str, Any]:
    """Segment one report and record which file its units came from."""
    from lynguine.access.documents import document_segment

    files_root = clean_str(root, "files")
    digest = file_sha256(Path(files_root) / path)
    units = document_segment(
        path,
        reader=clean_str(reader, "pdf"),
        strategy=clean_str(strategy, "pub_dialogue.v1"),
        aspect=clean_str(aspect, "body_chunks"),
        root=files_root,
        min_chunk_words=int(min_chunk_words),
        min_chunk_chars=int(min_chunk_chars),
        max_chunk_words=int(max_chunk_words),
        on_sparse_text=clean_str(on_sparse_text, "warn"),
        sentence_fallback_target_words=int(sentence_fallback_target_words),
        sentence_fallback_min_paragraphs=int(sentence_fallback_min_paragraphs),
        min_text_coverage=float(min_text_coverage),
        filter_chrome=_flag(filter_chrome),
    )
    return {"units": units, "source_sha256": digest, "source_current": True}


@candidate(
    "check_source_current",
    Spec(
        inputs={
            "name": "str",
            "filename": "str",
            "kind": "str",
            "root": "str",
            "source_sha256": "str",
            "refresh_segment": "any",
        },
        outputs={"source_current": "bool", "refresh_segment": "bool"},
        effect="read-io",
    ),
    note=(
        "CIP-0005: whether a report's units were read from the file now in files/, "
        "ticking refresh_segment when not. Units with no recorded hash are not current."
    ),
)
def check_source_current(
    name: str,
    filename: str = "",
    kind: str = "pdf",
    root: str = "files",
    source_sha256: str = "",
    refresh_segment: Any = False,
) -> Dict[str, Any]:
    """Compare the recorded hash with the file that would be segmented now.

    A tick made by hand on ``refresh_segment`` is kept.
    """
    recorded = clean_str(source_sha256)
    path = segment_target(name=name, filename=filename, kind=kind)["segment_path"]
    current = bool(recorded) and recorded == file_sha256(Path(clean_str(root, "files")) / path)
    return {
        "source_current": current,
        "refresh_segment": _flag(refresh_segment) or not current,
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
