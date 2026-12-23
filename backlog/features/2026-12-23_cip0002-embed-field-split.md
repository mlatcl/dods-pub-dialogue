---
id: "2026-12-23_cip0002-embed-field-split"
title: "Split 02_embed input and output phrase fields"
status: "Completed"
priority: "High"
created: "2026-12-23"
last_updated: "2026-12-23"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0002"]
tags: ["cip0002", "embedding", "multiverse"]
---

# Task: Split 02_embed input and output phrase fields

## Description

`02_embed` currently reads and writes `extraction_phrases`, so phrases updated upstream in `02_extract` never propagate into embeddings or clusters. Separate the live upstream phrase list (`extraction_phrases`, `refresh: true`, not cached) from the embedded output (`embedded_phrases`, cached), and migrate existing cached vectors where phrase text is unchanged.

## Acceptance Criteria

- [x] `merge_phrase_lists` populates `extraction_phrases` with `refresh: true` from `02_extract`, without saving `extraction_phrases` in `_embed_cache.parquet`.
- [x] The embedding compute writes to `embedded_phrases`, and `phrases.parquet` explodes `embedded_phrases`.
- [x] Units whose `extraction_phrases` and `embedded_phrases` texts differ appear out of date and are re-embedded by "Embed all".
- [x] Cache migration copies existing vectors into `embedded_phrases` wherever phrase text matches, avoiding unnecessary re-embedding.
- [x] Tests verify that changing a unit's upstream phrases updates what `02_embed` offers and saves, while reopening an unchanged store preserves all vectors.

## Related

- CIP: 0002 (`cip/cip0002.md`)

## Progress Updates

### 2026-12-23
Task created from accepted CIP-0002 with Ready status.

### 2026-12-23 (Completed)
Split `02_embed.md` into transient `extraction_phrases` (`omit_columns` on `_embed_cache.parquet`) and cached `embedded_phrases` (exploded into `phrases.parquet`). Added `analysis/embed_sync.py`, `_compute/embed.py` (`check_embed_out_of_date`), `scripts/migrate_embed_cache.py`, and regression tests in `tests/test_cip0002_axes.py` and `tests/test_dataflow_architecture.py`.
