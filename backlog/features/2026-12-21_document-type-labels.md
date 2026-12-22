---
id: "2026-12-21_document-type-labels"
title: "Label each corpus document by type (dialogue report, survey, tracker, evaluation, summary)"
status: "Proposed"
priority: "Medium"
created: "2026-12-21"
last_updated: "2026-12-21"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-21_stage-0-fetch-source-pdfs"]
tags: ["assess", "corpus", "metadata"]
---

# Task: Label each corpus document by type

## Description

The 66 documents are not all public dialogue reports. Some are attitude surveys, tracker waves, evaluation reports, or partial documents (executive summaries, covers). We decided to keep the surveys in the corpus, but to label every document so that results can be split by type and checked for consistency.

Add a `document_type` column to the corpus metadata (`_data/corpus/corpus_metadata.yml`, carried through `scripts/build_documents_from_metadata.py` into `documents.yml`). Proposed values:

- `dialogue_report` — final report of a deliberative public dialogue
- `survey` — one-off attitude survey or poll
- `tracker` — repeated survey wave
- `evaluation` — evaluation of a dialogue process, not the dialogue itself
- `summary` — executive summary or other partial document
- `other` — with a note

Add a second column, `coverage` (`full` or `partial`), so partial documents are flagged independently of type.

This is question-agnostic description of the data, so it belongs in assess, not address. The labels must not depend on what the downstream analysis is asking.

## Acceptance Criteria

- [ ] Every row in `corpus_metadata.yml` has `document_type` and `coverage`.
- [ ] `build_documents_from_metadata.py` writes both fields into `documents.yml`, and `documents.example.yml` shows them.
- [ ] A short assess-stage check reports counts by type and by type and year, and fails if any document is unlabelled.
- [ ] Labels are reviewed document by document (in the review pass, record the evidence for non-obvious cases in the `notes` field).
- [ ] Later stages can filter or group on `document_type` through parameters, with no default filtering.

## Implementation Notes

- Start from the flags in `_data/corpus/sources.yml` notes and the findings listed in `2026-12-21_stage-0-fetch-source-pdfs`.
- A backlog task is sufficient. This adds two metadata columns with no change to the stage topology or to how any stage reads its inputs. A CIP would be warranted if labels began to drive pipeline behaviour (for example, type-specific prompts).

## Related

- `2026-12-21_stage-0-fetch-source-pdfs`

## Progress Updates

### 2026-12-21
Task created with Proposed status.
