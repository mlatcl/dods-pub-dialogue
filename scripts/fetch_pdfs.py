#!/usr/bin/env python3
"""Download the corpus PDFs listed in _data/corpus/sources.yml into files/pdfs/.

Access only: this fetches bytes and records what it did. It does not clean,
filter, or interpret anything (that is assess and address).

For each entry of kind ``pdf`` whose file is missing, download ``source_url``.
Publisher sites behind a bot challenge (Cloudflare) answer plain downloads with
403 or an HTML page; in that case fall back to the Internet Archive's raw copy
of the same URL. Existing files are never overwritten unless ``--force``.

Entries of kind ``html_print`` are browser prints of a web page, so there is
no PDF to download; they are reported and skipped.

After download the sha256 is compared with the hash of the copy the analysis
ran on. A mismatch is reported, not fatal: publishers re-export PDFs, and
``verification: same_document`` entries are expected to differ in bytes.
"""

from __future__ import annotations

import argparse
import time
import hashlib
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sources", type=Path, default=ROOT / "_data/corpus/sources.yml")
    ap.add_argument("--dest", type=Path, default=ROOT / "files/pdfs")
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
    for entry in entries:
        name, target = entry["filename"], args.dest / entry["filename"]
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
    print(counts)
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
