---
id: "2026-12-21_cip0001-mixed-corpus-chunking"
title: "Check that 01_chunk and later stages handle a mixed PDF and markdown corpus"
status: "Completed"
priority: "High"
created: "2026-12-21"
last_updated: "2026-12-21"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-21_cip0001-sources-and-catalog-for-html"]
related_cips: ["0001"]
tags: ["cip0001", "access", "corpus"]
---

# Task: Check that 01_chunk and later stages handle a mixed PDF and markdown corpus

## Description

Run segmentation (`pub_dialogue.v1`, `body_chunks`) over the seven markdown documents and confirm the chunks are produced and well-formed. Audit later stages for any use of page numbers or the `pdf` reader, which do not exist for these documents.

## Acceptance Criteria

- [x] Each of the seven yields chunks with unique `unit_id`s and the same fields as the PDF chunks.
- [x] A grep and read of `_compute/` and the stage configs lists every use of page position, and each is shown to tolerate absence.
- [x] A test covers segmentation of one markdown fixture through `lynguine.access.documents.segment`.

## Related

- CIP: 0001 (`cip/cip0001.md`)
- `2026-12-21_stage-0-fetch-source-pdfs`

## Progress Updates

### 2026-12-21
Task created from accepted CIP-0001 with Ready status.

### 2026-12-21
Implemented on branch `cip0001-html-ingestion`; see the CIP for the measured comparison. Status set to Completed pending user validation.
