#!/usr/bin/env python3
"""Download the corpus sources listed in _data/corpus/sources.yml.

Access only: this fetches bytes and records what it did. It does not clean,
filter, or interpret anything (that is assess and address).

Entries of kind ``pdf`` are downloaded to ``files/pdfs/`` when missing.
Publisher sites behind a bot challenge (Cloudflare) answer plain downloads with
403 or an HTML page; in that case fall back to the Internet Archive's raw copy
of the same URL. Existing files are never overwritten unless ``--force``.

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
``--record`` writes ``retrieved``, ``sha256_html`` and ``sha256`` back into
``sources.yml`` for html entries.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml
from bs4 import BeautifulSoup
from markdownify import markdownify

ROOT = Path(__file__).resolve().parents[1]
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


def fetch_html_entry(entry: dict, files_root: Path, force: bool) -> dict | None:
    """Fetch and convert one html entry; return fields to record, or None if present."""
    markdown_path = files_root / entry["filename"]
    raw_path = markdown_path.with_suffix(".html")
    if markdown_path.exists() and raw_path.exists() and not force:
        return None
    data, used = fetch_html(entry["source_url"])
    retrieved = datetime.date.today().isoformat()
    markdown = html_to_markdown(
        data,
        scope=entry.get("html_scope", "main"),
        source_url=entry["source_url"],
        retrieved=retrieved,
    )
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(data)
    markdown_path.write_text(markdown, encoding="utf-8")
    return {
        "retrieved": retrieved,
        "sha256_html": hashlib.sha256(data).hexdigest(),
        "sha256": hashlib.sha256(markdown.encode("utf-8")).hexdigest(),
        "_used": used,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sources", type=Path, default=ROOT / "_data/corpus/sources.yml")
    ap.add_argument("--dest", type=Path, default=ROOT / "files/pdfs")
    ap.add_argument(
        "--files-root",
        type=Path,
        default=ROOT / "files",
        help="root for html entries; their filename is relative to it",
    )
    ap.add_argument("--record", action="store_true", help="write html hashes back to sources.yml")
    ap.add_argument("--only", nargs="*", help="restrict to these filenames or Names")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    ap.add_argument("--dry-run", action="store_true", help="list what would be fetched")
    args = ap.parse_args()

    entries = yaml.safe_load(args.sources.read_text())
    if args.only:
        wanted = set(args.only)
        entries = [e for e in entries if e["filename"] in wanted or e["Name"] in wanted]
    args.dest.mkdir(parents=True, exist_ok=True)

    counts = {"fetched": 0, "present": 0, "skipped_html": 0, "failed": 0, "hash_differs": 0}
    sources_text = args.sources.read_text()
    for entry in entries:
        name, target = entry["filename"], args.dest / entry["filename"]
        if entry.get("kind") == "html":
            if args.dry_run:
                print(f"WOULD  {name} <- {entry['source_url']} (html, scope {entry.get('html_scope', 'main')})")
                continue
            try:
                recorded = fetch_html_entry(entry, args.files_root, args.force)
            except RuntimeError as exc:
                print(f"FAIL   {name}: {exc}", file=sys.stderr)
                counts["failed"] += 1
                continue
            if recorded is None:
                print(f"OK     {name}: already present")
                counts["present"] += 1
                continue
            counts["fetched"] += 1
            used = recorded.pop("_used")
            previous = entry.get("sha256_html")
            if previous is None:
                note = "first fetch"
            elif previous == recorded["sha256_html"]:
                note = "page identical to recorded copy"
            else:
                note = "page differs from recorded copy"
            print(f"FETCH  {name}: {note} ({used})")
            if args.record:
                sources_text = record_fields(sources_text, entry["Name"], recorded)
            continue
        if entry.get("kind") == "html_print":
            print(f"SKIP   {name}: browser print of {entry['source_url']}")
            counts["skipped_html"] += 1
            continue
        if target.exists() and not args.force:
            print(f"OK     {name}: already present")
            counts["present"] += 1
            continue
        if args.dry_run:
            print(f"WOULD  {name} <- {entry['source_url']}")
            continue
        try:
            data, used = fetch_pdf(entry["source_url"])
        except RuntimeError as exc:
            print(f"FAIL   {name}: {exc}", file=sys.stderr)
            counts["failed"] += 1
            continue
        target.write_bytes(data)
        counts["fetched"] += 1
        digest = hashlib.sha256(data).hexdigest()
        if digest == entry.get("sha256"):
            print(f"FETCH  {name}: identical to analysed copy ({used})")
        else:
            counts["hash_differs"] += 1
            print(
                f"FETCH  {name}: bytes differ from analysed copy "
                f"(recorded verification: {entry.get('verification')}) ({used})"
            )
    if args.record and not args.dry_run:
        args.sources.write_text(sources_text)
    print(counts)
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
