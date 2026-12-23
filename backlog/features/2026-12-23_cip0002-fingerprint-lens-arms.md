---
id: "2026-12-23_cip0002-fingerprint-lens-arms"
title: "Add lens_run and sigma2_rule arm selection to 07_fingerprint"
status: "Completed"
priority: "High"
created: "2026-12-23"
last_updated: "2026-12-23"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0002"]
tags: ["cip0002", "lenses", "fingerprint", "multiverse"]
---

# Task: Add lens_run and sigma2_rule arm selection to 07_fingerprint

## Description

`04_grain` saves soft-membership weights for every lens run and `sigma2` rule, yet `07_fingerprint` reads only the headline weights at constrained `sigma2`. Add `lens_run` (default `0`) and `sigma2_rule` (default `constrained`) parameters to `07_fingerprint` and select the matching weight matrix and lens names via a pure helper function.

## Acceptance Criteria

- [x] `07_fingerprint` exposes `lens_run` (default `0`) and `sigma2_rule` (default `constrained`).
- [x] Pure selection helper returns the weight matrix from `soft_weight_arms[kind]["run{r}/{rule}"]` and the corresponding lens names (`concern_lens_headline` / `benefit_lens_headline` for run 0; `*_lens_runs[r - 1]` for runs 1–5), preserving explicit lens column order.
- [x] Default parameters (`lens_run: 0`, `sigma2_rule: constrained`) reproduce current fingerprint outputs identically.
- [x] Tests verify all 20 `(lens_run, sigma2_rule)` arms produce finite outputs with aligned lens names.

## Related

- CIP: 0002 (`cip/cip0002.md`)

## Progress Updates

### 2026-12-23
Task created from accepted CIP-0002 with Ready status.

### 2026-12-23 (Completed)
Added `select_lens_arm` to `analysis/fingerprint.py`, persisted `lens_arm_names` from `ppca_lens_soft_weights` in `_compute/lenses.py` and `04_grain.md`, wired `lens_run` and `sigma2_rule` into `_data/07_fingerprint/parameters.yml`, `07_fingerprint.md`, and `compute_ai_fingerprint`, and verified all 24 arms (`run0..run5` across four `sigma2` rules) against both synthetic fixtures and `_data/corpus/lenses.yml`.
