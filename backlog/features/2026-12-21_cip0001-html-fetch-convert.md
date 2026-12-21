---
id: "2026-12-21_cip0001-html-fetch-convert"
title: "Fetch web-published reports as HTML and convert to markdown"
status: "Ready"
priority: "High"
created: "2026-12-21"
last_updated: "2026-12-21"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0001"]
tags: ["cip0001", "access", "corpus"]
---

# Task: Fetch web-published reports as HTML and convert to markdown

## Description

Extend the stage 0 fetch so that `sources.yml` entries with `kind: html` are downloaded as raw HTML (kept unaltered), converted to markdown, and recorded with the retrieval date and both hashes. Rename `scripts/fetch_pdfs.py` to `scripts/fetch_sources.py`, since it no longer fetches only PDFs.

## Acceptance Criteria

- [ ] `kind: html` entries are fetched to `files/html/<Name>.html` (raw bytes) and `files/html/<Name>.md` (converted).
- [ ] Conversion keeps the page body; `html_scope: main` selects the `<main>` element instead. Script, style, noscript and SVG content is dropped, since it is never text.
- [ ] Output records `retrieved`, `sha256_html` and `sha256` (of the markdown); re-fetch does not overwrite unless `--force`.
- [ ] Offline unit tests on a saved fixture page cover conversion and hashing.
- [ ] `html_print` is retained as a legacy kind and reported, not silently skipped.

## Related

- CIP: 0001 (`cip/cip0001.md`)
- `2026-12-21_stage-0-fetch-source-pdfs`

## Progress Updates

### 2026-12-21
Task created from accepted CIP-0001 with Ready status.
