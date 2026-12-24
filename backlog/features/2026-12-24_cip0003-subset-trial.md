---
id: "2026-12-24_cip0003-subset-trial"
title: "Trial the variants on a subset of reports"
status: "Proposed"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-24"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-24_cip0003-arms-stage", "2026-12-24_cip0003-declare-variants"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "trial", "cost"]
---

# Task: Trial the variants on a subset of reports

## Description

Run all four variants end to end on a small subset of reports, including both alternative prompts, before spending on the full corpus. Measure calls and cost per report so the full runs can be budgeted, and check that `10_arms` and the gathering step work across variant folders.

## Acceptance Criteria

- [ ] Every variant completes on the subset, with its run record written.
- [ ] Calls and cost per report are recorded for prompts B and C, with a projection for the full corpus.
- [ ] `10_multiverse` reads the subset's five arms files (tests whether `yaml_directory` can read variant folders).

## Related

- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status.
