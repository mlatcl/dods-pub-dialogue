---
id: "2026-12-30_cip0005-corpus-and-labels"
title: "Settle the 73 reports and make sources.yml the only source of labels"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "features"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0005"]
tags: ["cip0005", "corpus", "metadata"]
---

# Task: Settle the 73 reports and make sources.yml the only source of labels

## Description

Apply CIP-0005 sections 1 to 3: the report changes, one technology label per report, `sources.yml` as the only place a label or year is edited, and the check against the review spreadsheet. Remove individual names from the comments and notes in `sources.yml`.

## Acceptance Criteria

- [x] The roster has 73 unique reports and the label counts match CIP-0005 section 2.
- [x] A label or year changed in `sources.yml` reaches `corpus_metadata.yml` even where a value exists.
- [x] `technology_data_split` is gone from the stages, stores and code.
- [x] The spreadsheet check passes on the agreed sheet and fails on a changed label, a changed year, a missing report and an extra report; an exported sheet passes it.
- [x] The README gives the classification principles.

## Related

- CIP: 0005 (`cip/cip0005.md`)

## Progress Updates

### 2026-12-30
Task created on `cip0005-final-corpus` after CIP-0005 was accepted.
Implemented with tests; the live stores have not been changed.
