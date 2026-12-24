---
id: "2026-12-24_cip0003-gather-and-report"
title: "Gather the branches and report the multiverse in 10_multiverse"
status: "Proposed"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-24"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-24_cip0003-arms-stage"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "reporting"]
---

# Task: Gather the branches and report the multiverse in 10_multiverse

## Description

Give `10_multiverse` a declared, read-only input for the five `multiverse_arms.yml` files and write `multiverse.yml`. Match lenses and clusters to the primary run by centroid cosine similarity, reporting match quality and counting unmatched items as "not found". For each headline finding in CIP-0003, report the primary estimate, the range, the share of its distinct results in which it holds (out of 200, 15 or 5; no cut-off), the choice that moves it most, and the configurations where it reverses or is not found.

## Acceptance Criteria

- [ ] A missing or out-of-date branch gives "incomplete" and no percentages.
- [ ] Checks for five branches, 200 fingerprint, 15 cross-cutting, 5 distance and 5 temporal results per kind.
- [ ] Matching a branch to itself pairs every lens and cluster with itself.
- [ ] Expanding the results reproduces the 600 rows from `enumerate_multiverse_configs`.
- [ ] Report lists every headline finding from CIP-0003 with the fields above.

## Related

- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status. Can be built and tested on synthetic arms files before the variant runs.
