---
id: "2026-12-21_cip0001-print-vs-html-comparison"
title: "Quantify the print-to-PDF artefacts removed by the HTML route"
status: "Completed"
priority: "Medium"
created: "2026-12-21"
last_updated: "2026-12-21"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-21_cip0001-mixed-corpus-chunking"]
related_cips: ["0001"]
tags: ["cip0001", "access", "corpus"]
---

# Task: Quantify the print-to-PDF artefacts removed by the HTML route

## Description

For each of the seven documents compare chunk counts, word counts, and the share of chunks that are repeated page chrome (headers, footers, URLs, dates) between the printed PDF and the HTML markdown, under `html_scope: body` and `html_scope: main`. Use the result to decide the default scope, and record it in the CIP.

## Acceptance Criteria

- [x] A script or notebook produces a per-document table (words, chunks, repeated-line share) for PDF, html-main and html-body.
- [x] The CIP records the chosen default `html_scope` with the numbers.
- [x] The results label the earlier runs for these seven documents as computed from printed PDFs.

## Related

- CIP: 0001 (`cip/cip0001.md`)
- `2026-12-21_stage-0-fetch-source-pdfs`

## Progress Updates

### 2026-12-21
Task created from accepted CIP-0001 with Ready status.

### 2026-12-21
Implemented on branch `cip0001-html-ingestion`; see the CIP for the measured comparison. Status set to Completed pending user validation.
