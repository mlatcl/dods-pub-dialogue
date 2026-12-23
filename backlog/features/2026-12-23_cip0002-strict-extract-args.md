---
id: "2026-12-23_cip0002-strict-extract-args"
title: "Report unknown arguments in llm_extract_phrases and declare max_items"
status: "Completed"
priority: "Medium"
created: "2026-12-23"
last_updated: "2026-12-23"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0002"]
tags: ["cip0002", "extraction", "parameters", "vongole"]
---

# Task: Report unknown arguments in llm_extract_phrases and declare max_items

## Description

`llm_extract_phrases` in `vongole` silently ignores unrecognised keyword arguments (which previously hid a misspelled `tech_words` setting), and the 8-phrase per-pass cap (`max_items: 8`) is applied without being declared in `02_extract` parameters. Make `llm_extract_phrases` reject or warn on unknown arguments, and declare `max_items: 8` explicitly in `_data/02_extract/parameters.yml`.

## Acceptance Criteria

- [x] `vongole`'s `llm_extract_phrases` raises or logs a clear error/warning when passed unknown arguments, covered by a unit test.
- [x] `_data/02_extract/parameters.yml` and `02_extract.md` explicitly pass `max_items: 8`.
- [x] Study test confirms an unrecognised argument to the extraction wrapper is surfaced rather than ignored.

## Related

- CIP: 0002 (`cip/cip0002.md`)

## Progress Updates

### 2026-12-23
Task created from accepted CIP-0002 with Ready status.

### 2026-12-23 (Completed)
Added `check_extract_kwargs` in `vongole/functions/phrases.py` (committed on `cip0002-strict-extract-args`), wired `max_items: 8` into `_data/02_extract/parameters.yml`, `02_extract.md`, `_compute/extract.py`, and `scripts/reparse_extracts.py`, removed unused `technology` and `year` `row_args` from `02_extract.md`, and added unit tests in both `vongole` and `tests/test_cip0002_axes.py`.
