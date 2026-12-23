---
id: "2026-12-23_cip0002-pipeline-axes-metadata"
title: "Correct multiverse axis keys in pipeline.yml and documentation"
status: "Ready"
priority: "High"
created: "2026-12-23"
last_updated: "2026-12-23"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-23_cip0002-fingerprint-lens-arms"]
related_cips: ["0002"]
tags: ["cip0002", "parameters", "multiverse", "documentation"]
---

# Task: Correct multiverse axis keys in pipeline.yml and documentation

## Description

`_data/corpus/pipeline.yml` marks `n_lens_runs` and `sigma2_rules` (which configure how many runs `04_grain` generates) as multiverse axes instead of `lens_run` and `sigma2_rule` (which select the arm). Update `pipeline.yml`, `GAP.md`, and `METHODS_MAP.md`, and add a test checking that every `multiverse_eligible: true` parameter is read by at least one compute.

## Acceptance Criteria

- [ ] `pipeline.yml` marks `lens_run` and `sigma2_rule` (and single-arm `baseline` where applicable) as the `multiverse_eligible` axes rather than `n_lens_runs` and `sigma2_rules`.
- [ ] `GAP.md` and `METHODS_MAP.md` reflect the updated parameter names and stage responsibilities.
- [ ] Automated test verifies that every key marked `multiverse_eligible: true` in `pipeline.yml` is consumed by at least one stage compute.

## Related

- CIP: 0002 (`cip/cip0002.md`)

## Progress Updates

### 2026-12-23
Task created from accepted CIP-0002 with Ready status.
