"""Fetch the corpus sources listed in ``_data/corpus/sources.yml``.

Access only: this fetches bytes, converts web pages to markdown, and records
what it did. It does not clean, filter or interpret anything (that is assess
and address). One implementation, two entry points: the ``fetch_source``
candidate in ``_compute/fetch.py`` (stage ``00_fetch``) and the command-line
wrapper ``scripts/fetch_sources.py``.

Entries of kind ``pdf`` are downloaded to ``<files_root>/pdfs/`` when missing.
Publisher sites behind a bot challenge (Cloudflare) answer plain downloads with
403 or an HTML page; in that case fall back to the Internet Archive's raw copy
of the same URL. Existing files are never overwritten unless ``force``.

Entries of kind ``html`` (CIP-0001) are web-published reports. The raw page is
kept unaltered as ``files/html/<Name>.html`` and converted to
``files/html/<Name>.md``, which is what segmentation reads. The conversion
keeps the page's ``<main>`` element, falling back to ``<body>`` for pages
without one (``html_scope: body`` forces the whole body), and drops script,
style, noscript and SVG content, which is never text. Images are dropped and
links keep their text but not their target; the raw page keeps both. Finer
chrome removal (related-links panels and the like) is an assess step.

Entries of kind ``html_print`` are the legacy browser prints of a web page;
there is nothing to download and they are reported and skipped.

After download the sha256 is compared with the recorded hash. A mismatch is
reported, not fatal: publishers re-export PDFs and edit pages, and
``verification: same_document`` entries are expected to differ in bytes.
"""

from __future__ import annotations

import datetime
import hashlib
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Mapping

import yaml
from bs4 import BeautifulSoup
from markdownify import markdownify

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Safari/605.1.15"
)
WAYBACK = "https://web.archive.org/web/2025id_/{url}"


def fetch(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_pdf(url: str) -> tuple[bytes, str]:
    """Return (bytes, url actually used). Fall back to the Wayback raw copy."""
    last_error = ""
    candidates = [url]
    if "web.archive.org" not in url:
        candidates.append(WAYBACK.format(url=url))
    for candidate in candidates:
        data = None
        for attempt in range(3):
            try:
                data = fetch(candidate)
                break
            except urllib.error.HTTPError as exc:
                last_error = f"{candidate}: {exc}"
                if exc.code != 429:
                    break
                time.sleep(5 * (attempt + 1))
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = f"{candidate}: {exc}"
                break
        if data is None:
            continue
        if data[:5] == b"%PDF-":
            return data, candidate
        last_error = f"{candidate}: response is not a PDF"
    raise RuntimeError(last_error)


def fetch_html(url: str) -> tuple[bytes, str]:
    """Return (bytes, url actually used) for a web page, with Wayback fallback."""
    last_error = ""
    candidates = [url]
    if "web.archive.org" not in url:
        candidates.append(WAYBACK.format(url=url))
    for candidate in candidates:
        for attempt in range(3):
            try:
                data = fetch(candidate)
            except urllib.error.HTTPError as exc:
                last_error = f"{candidate}: {exc}"
                if exc.code != 429:
                    break
                time.sleep(5 * (attempt + 1))
                continue
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = f"{candidate}: {exc}"
                break
            if data[:5] == b"%PDF-" or b"<" not in data[:4096]:
                last_error = f"{candidate}: response is not an HTML page"
                break
            return data, candidate
    raise RuntimeError(last_error)


def html_to_markdown(
    html: bytes,
    *,
    scope: str = "main",
    source_url: str = "",
    retrieved: str = "",
) -> str:
    """Convert a web page to markdown for the lynguine markdown reader.

    ``scope`` is ``main`` (the ``<main>`` element, falling back to the body when
    the page has none) or ``body`` (the whole page body). Scripts, styles,
    images and link targets are dropped; everything else is kept. Each paragraph, list item and table row is
    one line, because the markdown reader forms blocks from lines.
    """
    if scope not in ("body", "main"):
        raise ValueError(f"html_scope must be 'body' or 'main', not {scope!r}")
    soup = BeautifulSoup(html, "lxml")
    root = (soup.find("main") if scope == "main" else None) or soup.body or soup
    for tag in root(["script", "style", "noscript", "svg", "template"]):
        tag.decompose()
    for node in root.find_all(string=True):
        if node.find_parent("pre") is None:
            node.replace_with(re.sub(r"\s+", " ", str(node)))
    body = markdownify(str(root), heading_style="ATX", strip=["img", "a"])
    body = re.sub(r"[ \t]+\n", "\n", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"
    front = {
        "source_url": source_url,
        "retrieved": retrieved,
        "html_scope": scope,
        "title": soup.title.get_text(strip=True) if soup.title else "",
    }
    return "---\n" + yaml.safe_dump(front, sort_keys=False, allow_unicode=True) + "---\n\n" + body


def record_fields(text: str, name: str, fields: dict[str, str]) -> str:
    """Set ``fields`` in the ``- Name: <name>`` block of sources.yml text.

    Edits lines in place so comments and layout elsewhere are preserved.
    """
    lines = text.split("\n")
    start = next(i for i, ln in enumerate(lines) if ln.strip() == f"- Name: {name}")
    end = start + 1
    while end < len(lines) and lines[end].startswith("  "):
        end += 1
    for key, value in fields.items():
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            value = f'"{value}"'  # keep ISO dates as strings, not YAML dates
        new = f"  {key}: {value}"
        for i in range(start + 1, end):
            if lines[i].startswith(f"  {key}:"):
                lines[i] = new
                break
        else:
            lines.insert(end, new)
            end += 1
    return "\n".join(lines)


def _result(status: str, **extra: Any) -> dict[str, Any]:
    base = {
        "status": status,
        "url_used": "",
        "bytes": 0,
        "sha256": "",
        "hash_status": "",
        "note": "",
        "record": {},
    }
    base.update(extra)
    return base


def _compare(digest: str, recorded: str | None) -> str:
    if not recorded:
        return "unrecorded"
    return "identical" if digest == recorded else "differs"


def _present(path: Path, recorded: str | None) -> dict[str, Any]:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    return _result(
        "present",
        bytes=len(data),
        sha256=digest,
        hash_status=_compare(digest, recorded),
        note="already present; not downloaded",
    )


def local_file(
    entry: Mapping[str, Any], files_root: Path, *, pdf_dir: Path | None = None
) -> str:
    """Path, relative to ``files_root``, of the viewable local copy, or ``""``.

    For ``kind: html`` this is the raw page, and the converted markdown must
    also exist; for ``kind: pdf`` it is the PDF.
    """
    kind = entry.get("kind") or "pdf"
    if kind == "html":
        markdown_path = files_root / entry["filename"]
        raw_path = markdown_path.with_suffix(".html")
        if markdown_path.exists() and raw_path.exists():
            return raw_path.relative_to(files_root).as_posix()
        return ""
    if kind == "pdf":
        target = (pdf_dir or files_root / "pdfs") / entry["filename"]
        if target.exists():
            return Path(os.path.relpath(target, files_root)).as_posix()
    return ""


_PDF_DATE = re.compile(r"D:(\d{4})(\d{2})?(\d{2})?")
_HTML_DATE = re.compile(
    r'(?:datePublished"?\s*[:=]\s*"?|article:published_time"\s+content="|<time[^>]*datetime=")(\d{4}-\d{2}-\d{2})'
)


def year_hint(
    entry: Mapping[str, Any], files_root: Path, *, pdf_dir: Path | None = None
) -> str:
    """A date the downloaded file gives for itself, to check the recorded year.

    Access only: it reports what the file says and decides nothing. For a PDF
    it is the creation date in the document info; for a web page the
    published date in its markup, when there is one. Returns e.g.
    ``"2007-06-25 (PDF created)"``, or ``""`` when the file is absent or
    carries no date. A creation date is often later than the publication
    date, so it is a hint to compare with ``year``, not a replacement.
    """
    local = local_file(entry, files_root, pdf_dir=pdf_dir)
    if not local:
        return ""
    path = files_root / local
    if path.suffix.lower() == ".pdf":
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:  # older PyMuPDF
            try:
                import fitz  # type: ignore
            except ImportError:
                return ""
        try:
            with fitz.open(path) as doc:
                raw = (doc.metadata or {}).get("creationDate") or ""
        except Exception:
            return ""
        match = _PDF_DATE.match(raw)
        if not match:
            return ""
        year, month, day = match.groups()
        date = "-".join(part for part in (year, month, day) if part)
        return f"{date} (PDF created)"
    if path.suffix.lower() == ".html":
        match = _HTML_DATE.search(path.read_text(errors="ignore"))
        return f"{match.group(1)} (page published)" if match else ""
    return ""


def fetch_html_entry(entry: Mapping[str, Any], files_root: Path, force: bool = False) -> dict[str, Any]:
    """Fetch and convert one ``kind: html`` entry under ``files_root``."""
    markdown_path = files_root / entry["filename"]
    raw_path = markdown_path.with_suffix(".html")
    if markdown_path.exists() and raw_path.exists() and not force:
        return _present(raw_path, entry.get("sha256_html"))
    data, used = fetch_html(entry["source_url"])
    retrieved = datetime.date.today().isoformat()
    markdown = html_to_markdown(
        data,
        scope=entry.get("html_scope") or "main",
        source_url=entry["source_url"],
        retrieved=retrieved,
    )
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(data)
    markdown_path.write_text(markdown, encoding="utf-8")
    page_hash = hashlib.sha256(data).hexdigest()
    previous = entry.get("sha256_html")
    if not previous:
        note = "first fetch"
    elif previous == page_hash:
        note = "page identical to recorded copy"
    else:
        note = "page differs from recorded copy"
    return _result(
        "fetched",
        url_used=used,
        bytes=len(data),
        sha256=page_hash,
        hash_status=_compare(page_hash, previous),
        note=note,
        record={
            "retrieved": retrieved,
            "sha256_html": page_hash,
            "sha256": hashlib.sha256(markdown.encode("utf-8")).hexdigest(),
        },
    )


def fetch_pdf_entry(
    entry: Mapping[str, Any], pdf_dir: Path, force: bool = False
) -> dict[str, Any]:
    """Download one ``kind: pdf`` entry into ``pdf_dir``."""
    target = pdf_dir / entry["filename"]
    if target.exists() and not force:
        return _present(target, entry.get("sha256"))
    data, used = fetch_pdf(entry["source_url"])
    pdf_dir.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    status = _compare(digest, entry.get("sha256"))
    note = (
        "identical to analysed copy"
        if status == "identical"
        else f"bytes differ from analysed copy (recorded verification: {entry.get('verification')})"
    )
    return _result(
        "fetched", url_used=used, bytes=len(data), sha256=digest, hash_status=status, note=note
    )


def fetch_source(
    entry: Mapping[str, Any],
    files_root: Path,
    *,
    pdf_dir: Path | None = None,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fetch one ``sources.yml`` entry; never raises for a bad download.

    Returns ``status`` (``fetched``, ``present``, ``would_fetch``, ``skipped``
    or ``failed``), the URL actually used, bytes, sha256, ``hash_status``
    (``identical``, ``differs`` or ``unrecorded``), a ``note``, and ``record``,
    the fields to write back to ``sources.yml`` (html entries only).
    """
    kind = entry.get("kind") or "pdf"
    pdf_dir = pdf_dir or files_root / "pdfs"
    if kind == "html_print":
        return _result("skipped", note=f"browser print of {entry['source_url']}; no download")
    if kind not in ("pdf", "html"):
        return _result("failed", note=f"unknown kind {kind!r}")
    if dry_run:
        return _result("would_fetch", note=f"{kind} <- {entry['source_url']}")
    try:
        if kind == "html":
            return fetch_html_entry(entry, files_root, force)
        return fetch_pdf_entry(entry, pdf_dir, force)
    except RuntimeError as exc:
        return _result("failed", note=str(exc))
