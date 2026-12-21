---
id: "2026-12-21_cip0001-sources-and-catalog-for-html"
title: "Switch the seven web-published documents to `kind: html` in sources.yml and the document catalog"
status: "Ready"
priority: "High"
created: "2026-12-21"
last_updated: "2026-12-21"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-21_cip0001-html-fetch-convert"]
related_cips: ["0001"]
tags: ["cip0001", "access", "corpus"]
---

# Task: Switch the seven web-published documents to `kind: html` in sources.yml and the document catalog

## Description

Change the seven `html_print` entries in `_data/corpus/sources.yml` to `kind: html`, and make `scripts/build_documents_from_metadata.py` read `sources.yml` so that those seven documents get `filename: html/<Name>.md` and `reader: markdown` in `documents.yml`. The `doc_id` stays `<Name>.pdf` so that downstream joins on `doc_id` and the metadata spreadsheet are unchanged.

## Acceptance Criteria

- [ ] The seven entries are `kind: html` with `retrieved` and hashes filled in.
- [ ] `documents.yml` and `documents.example.yml` list the seven with `reader: markdown`; the other 59 are unchanged.
- [ ] `doc_id` is identical to the previous value for all 66 documents.
- [ ] `files_glob` in `constants.yml` covers the html directory, or the catalog is shown not to depend on it.

## Related

- CIP: 0001 (`cip/cip0001.md`)
- `2026-12-21_stage-0-fetch-source-pdfs`

## Progress Updates

### 2026-12-21
Task created from accepted CIP-0001 with Ready status.
