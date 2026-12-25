---
id: "2026-12-25_cip0003-settle-matching-and-findings"
title: "Apply the matching rule and per-lens findings; withhold the verdict until the findings match the primary run"
status: "Completed"
priority: "High"
created: "2026-12-25"
last_updated: "2026-12-25"
category: "features"
owner: "Neil Lawrence"
dependencies: []
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "findings", "matching"]
---

# Task: Apply the matching rule and per-lens findings

## Description

Apply the answers to CIP-0003 open questions 7 to 9 (Neil Lawrence, 2026-12-25)
to the gather:

- **Question 8:** centre the centroids, match one-to-one, and stop using a
  cut-off that was chosen for uncentred vectors.
- **Question 9:** one finding per lens and per cluster.
- **Question 7:** the numbers have to come from the study's own primary run, so
  restating them is a separate task. This one makes the gather refuse a verdict
  until that is done, and shows what is needed to do it.

## Acceptance Criteria

- [x] Questions 7 to 9 are answered in CIP-0003, with the date and who decided.
- [x] Matching centres each branch and kind, and never uses an item twice.
- [x] A shift shared by every centroid does not change any match.
- [x] An item that is not found records whether another item took its match.
- [x] Each lens and each cluster in `findings.yml` is its own finding.
- [x] The gather is incomplete, and stores no findings, when `match_min_cosine` is unset or a finding does not match the primary run (name, value or direction).
- [x] With only the primary run available, the page shows the current value of every finding, all lens gaps, the largest cluster gaps, and the similarities needed to choose the cut-off.

## Related

- CIP: 0003 (open questions 7 to 9)
- Tasks: 2026-12-24_cip0003-gather-and-report, 2026-12-25_cip0003-restate-findings

## Progress Updates

### 2026-12-25
Task created with Proposed status.

Questions answered and recorded in the CIP. Moved to In Progress. Restating the
findings is now its own task, because it needs the primary run's stores.

Done. `match_vectors` centres and matches one-to-one, `findings.yml` has 25
findings (15 for one lens or cluster each), and `primary_report` fills the
"Primary run" section. `match_min_cosine` is unset, and an incomplete gather
stores no findings or matches. A cluster name shared by two clusters also
withholds the verdict. The findings still hold the 2026-12-24 values: see
2026-12-25_cip0003-restate-findings.
