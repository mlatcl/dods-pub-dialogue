---
id: "2026-12-30_cip0005-chunks-from-superseded-files"
title: "Chunks are kept after their report file is replaced"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "bugs"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0005"]
tags: ["cip0005", "chunks", "provenance"]
---

# Task: Chunks are kept after their report file is replaced

## Description

Three reports were replaced in `files/pdfs/` on 2026-12-21, but every branch still analyses the text of the earlier files (`2022_NuffieldBBSRC_Genome_Editing_Farmed_Animals`, `2016_DECC_Nuclear_Disposal_Facilities`, `2025_AdaLovelaceInstituteATI_FeelAboutAI`).

Two things combined. `01_chunk` skips a report that already has units and does not record which file they came from. The page also has no `execute` list, so `referia run --from 01_chunk --refresh` opened and saved it without segmenting anything. Nothing reported either.

Extraction has the same weakness downstream: it skips a unit that has a payload, and unit identifiers are positions within a file, so new text could inherit phrases from the old.

## Acceptance Criteria

- [x] `01_chunk` records the hash of the file each report was read from, and a run stops when it differs from the current file.
- [x] `referia run` segments reports that have no units.
- [x] A script removes superseded, removed and renamed reports from the chunk, extract, embedding and phrase stores, in the primary and the variants, and changes nothing without `--apply`.
- [x] Tests cover a replaced file, a removed report and a renamed report.

## Related

- CIP: 0005 (`cip/cip0005.md`)

## Progress Updates

### 2026-12-30
Task created on `cip0005-final-corpus` after CIP-0005 was accepted.
Implemented with tests; the live stores have not been changed.
