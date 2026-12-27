---
id: "2026-12-27_cip0004-run-phase1-branches"
title: "Run the phase 1 prompt-by-k branches through 10_arms"
status: "Completed"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-27_cip0004-declare-phase1-variants"]
related_cips: ["0004"]
tags: ["cip0004", "multiverse", "runs"]
---

# Task: Run the phase 1 prompt-by-k branches through 10_arms

## Description

Run `prompt_b_k60`, `prompt_b_k90`, `prompt_c_k60` and `prompt_c_k90` from `03_cluster` to `10_arms`. Accept the cluster-count checks that still expect k = 75. Do not call the extraction or embedding LLMs.

## Acceptance Criteria

- [x] Each new branch completes `03_cluster` through `10_arms`.
- [x] Each new branch is `current` and writes `multiverse_arms.yml`.
- [x] Existing `k60`, `k90`, `prompt_b` and `prompt_c` stores are unchanged.

## Related

- CIP: 0004 (`cip/cip0004.md`)

## Progress Updates

### 2026-12-27
Task created on `cip0004-prompt-k-grid` after CIP-0004 was accepted.

### 2026-12-27
`prompt_b_k60` completed through `10_arms` and is current. `prompt_b_k90` clustered and labelled, then `fit_ppca_soft_weights` failed on a HiGHS EMD infeasibility. The HiGHS fallback in `analysis/emd.py` now retries with a tighter feasibility tolerance. Resume of `prompt_b_k90` from `04_grain` and the two C grain runs are in progress. Status In Progress.

### 2026-12-27
All four new branches completed through `10_arms` and are current. `prompt_b` and `prompt_c` phrase stores, and the `k60`/`k90`/`prompt_b`/`prompt_c` codebooks, kept their hashes. Status Completed.
