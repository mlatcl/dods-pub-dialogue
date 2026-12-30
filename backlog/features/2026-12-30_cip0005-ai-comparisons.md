---
id: "2026-12-30_cip0005-ai-comparisons"
title: "Compare AI with three groups"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "features"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-30_cip0005-comparison-exclusion"]
related_cips: ["0005"]
tags: ["cip0005", "fingerprint", "multiverse"]
---

# Task: Compare AI with three groups

## Description

Apply CIP-0005 section 5: AI against all other domains (primary), against the others without Data and digital technologies, and against Data and digital technologies only. All three go through `07_fingerprint`, `10_arms` and the gather.

## Acceptance Criteria

- [x] The comparison groups hold 47, 28 and 19 reports, and none contains an AI or Science and research report.
- [x] Technology-weighted and pooled gaps are equal for the Data-only comparison, which is counted once.
- [x] Each branch has 100 fingerprint results per kind, and the gather expects them.
- [x] A finding names its comparison, and the primary comparison is the default.

## Related

- CIP: 0005 (`cip/cip0005.md`)

## Progress Updates

### 2026-12-30
Task created on `cip0005-final-corpus` after CIP-0005 was accepted.
Implemented with tests; the live stores have not been changed.
