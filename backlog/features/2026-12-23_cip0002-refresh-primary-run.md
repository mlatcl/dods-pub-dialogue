---
id: "2026-12-23_cip0002-refresh-primary-run"
title: "Refresh primary run with filtered extracts and split embed fields"
status: "Completed"
priority: "High"
created: "2026-12-23"
last_updated: "2026-12-24"
owner: "Neil Lawrence"
github_issue: ""
dependencies:
  - "2026-12-23_cip0002-embed-field-split"
  - "2026-12-23_cip0002-fingerprint-lens-arms"
  - "2026-12-23_cip0002-pipeline-axes-metadata"
  - "2026-12-23_cip0002-strict-extract-args"
related_cips: ["0002"]
tags: ["cip0002", "extraction", "embedding", "primary-run"]
---

# Task: Refresh primary run with filtered extracts and split embed fields

## Description

Downstream primary artefacts were computed before the technology-term filter and character cap were applied consistently. Re-parse stored extraction replies, re-extract cleared long units, and rerun stages `02_embed` through `08_temporal` so the primary baseline is clean before locking CIP-0003's headline findings.

## Acceptance Criteria

- [x] Stored replies in `_data/corpus/extracts.parquet` are re-parsed with the current technology filter, and cleared over-length units are re-extracted.
- [x] `02_embed` migrates unchanged phrase vectors and embeds only new or changed phrases into `phrases.parquet`.
- [x] Downstream primary stages (`03_cluster` through `08_temporal`) are rerun on the refreshed phrases.
- [x] Updated chunk and phrase counts, plus primary headline statistics (including privacy lens gap, permutation p-value, and PERMANOVA statistics), are recorded in `METHODS_MAP.md` ready for CIP-0003 review.

## Related

- CIP: 0002 (`cip/cip0002.md`)
- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-23
Task created from accepted CIP-0002 with Ready status.

### 2026-12-23 (Offline migration applied)
Ran `scripts/reparse_extracts.py --clear-long --write` (concerns: 25,173 to 24,810 phrases; benefits: 15,050 to 14,935 phrases; cleared three units over 4,000 characters: `2016_IpsosMORI_datascienceingovernment.pdf::c0006`, `2017_IpsosMORIRoyalSociety_DigitalNativesML.pdf::c0003`, `2017_IpsosMORIRoyalSociety_PublicViewsML.pdf::c0004`) and `scripts/migrate_embed_cache.py --write` (32,138 vectors reused onto `embedded_phrases`; 2,360 units / 7,607 phrases marked `refresh_embed = True`). Paid API stages (`02_extract` through `08_temporal`) remain queued.

### 2026-12-24 (Primary run refreshed)
Ran `referia run` for `03_cluster` through `08_temporal` with `--refresh`; every stage completed with no failed rows. The run needed two fixes first: lynguine no longer broadcasts singleton stores in `CustomDataFrame.empty` and column lookup (lynguine PR 140), and referia gained `args.grain: corpus` so a corpus-level button runs once instead of once per phrase row (referia PR 135; the same branch also releases each stage table between planning and execution, which cut the peak from about 14 GB to about 9 GB). The `execute` lists and `grain: corpus` markers are committed on `cip0002-primary-run`. Headline statistics are in `METHODS_MAP.md`.
