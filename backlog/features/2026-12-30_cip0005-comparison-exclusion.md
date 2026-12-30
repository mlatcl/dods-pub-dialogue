---
id: "2026-12-30_cip0005-comparison-exclusion"
title: "Leave Science and research out of the technology comparisons"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "features"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0005"]
tags: ["cip0005", "comparisons"]
---

# Task: Leave Science and research out of the technology comparisons

## Description

Apply CIP-0005 section 4. `comparison_excluded_technologies` is set once, on `05_shared`, and inherited. The excluded reports still shape phrases, clusters, lenses and the distance map. Add the mean-coverage permutation test beside the median one (question 2).

## Acceptance Criteria

- [x] Science and research is absent from the comparisons in `05_shared`, `06_distance`, `07_fingerprint`, `10_arms` and `11_corpus_sensitivity`, and present in the codebook and the distance matrix.
- [x] With no exclusion, results equal the earlier behaviour.
- [x] An excluded label that matches no report raises an error.
- [x] Each output records its numbers of reports and domains and the excluded labels.
- [x] `05_shared` reports a mean-coverage p-value, and the median p-value is unchanged.

## Related

- CIP: 0005 (`cip/cip0005.md`)

## Progress Updates

### 2026-12-30
Task created on `cip0005-final-corpus` after CIP-0005 was accepted.
Implemented with tests; the live stores have not been changed.
