---
id: "2026-12-27_cip0004-declare-phase1-variants"
title: "Declare the phase 1 prompt-by-k variants and reuse B and C stores"
status: "Completed"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0004"]
tags: ["cip0004", "multiverse", "variants"]
---

# Task: Declare the phase 1 prompt-by-k variants and reuse B and C stores

## Description

Declare `prompt_b_k60`, `prompt_b_k90`, `prompt_c_k60` and `prompt_c_k90` beside the four CIP-0003 variants. Each combined `set` names both the prompt and `n_vq`. Build the folders and link the existing B or C extracts, phrases, embeddings and stage records so the new branches start at `03_cluster` and do not re-extract.

## Acceptance Criteria

- [x] `variants.yml` keeps `k60`, `k90`, `prompt_b` and `prompt_c` and adds the four combined names.
- [x] A combined folder's `02_extract` parameters name `B_broader` or `C_no_decon`, its `03_cluster` parameters name the new `n_vq`, and its phrase store is the existing B or C store.
- [x] Opening `03_cluster` in a new folder makes no LLM call.
- [x] A k-only A folder still shares the primary extracts, as `k60` does today.

## Related

- CIP: 0004 (`cip/cip0004.md`)

## Progress Updates

### 2026-12-27
Task created on `cip0004-prompt-k-grid` after CIP-0004 was accepted. Implementation started.

### 2026-12-27
Phase 1 names declared. Combined folders built and linked to the existing B or C stores. `tests/test_cip0004_grid.py` passed. Status Completed.
