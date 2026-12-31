---
id: "2026-12-31_cip0005-embed-keeps-old-phrases"
title: "Old phrases stay in the embedding stores when a unit has none"
status: "Completed"
priority: "High"
created: "2026-12-31"
last_updated: "2026-12-31"
category: "bugs"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0005", "0002"]
tags: ["cip0005", "cip0002", "embeddings", "provenance"]
---

# Task: Old phrases stay in the embedding stores when a unit has none

## Description

The CIP-0005 primary run clustered 45,222 phrases, but the extracts hold 44,695. The other 527 come from 154 units whose current extraction found no concerns and no benefits. They are phrases from an earlier extraction, and are in every domain with more than a few reports (at most 3.2% of one, benefits in nanotechnology).

`02_embed` flags these units as out of date, but Embed skips a unit with no phrases (`skip_empty: extraction_phrases`), so nothing replaces the old list and it is exploded into `phrases.parquet`. No check reads the flag.

The renamed Environment Agency report has a related fault. `scripts/clear_superseded_units.py` renamed the units but not the `phrase_id`, `chunk_id` and `doc_id` held inside each phrase, so its phrases are still filed under `2016_EA_Nanotechnology_and_Environment`. Its year and technology are correct.

## Acceptance Criteria

- [x] `phrases.parquet` holds only phrases the current extraction has, with the extraction's identifiers. Vectors of unchanged phrases are reused.
- [x] A run stops before `03_cluster` if any unit has an extracted phrase without a vector.
- [x] The clearing script renames the identifiers inside phrases, and rewrites only the stores that change.
- [x] Tests cover a unit that loses all its phrases, one that loses some, and a renamed report.
- [x] The primary is rerun from `03_cluster` before findings are restated.

## Related

- CIP: 0005 (`cip/cip0005.md`), step 5
- CIP: 0002, which split `extraction_phrases` from `embedded_phrases`

## Progress Updates

### 2026-12-31
Task created on `cip0005-stale-phrases` after comparing the stores from the primary run.

Implemented with tests. In a rehearsal on a copy of the stores, `phrases.parquet` went from 45,222 rows to 44,695 (28,221 concern, 16,474 benefit), identical to the extracts, with every remaining vector unchanged and no paid calls. The live stores have not been changed. What remains is to run the clearing script for the renamed report and then `overnight.zsh`.

### 2026-12-31
Status Completed. The clearing script renamed the report in the live stores, and the primary was rerun from `03_cluster` to `10_arms`. It clustered 44,695 phrases, the same as the extracts.
