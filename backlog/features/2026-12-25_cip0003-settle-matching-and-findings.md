---
id: "2026-12-25_cip0003-settle-matching-and-findings"
title: "Settle the matching rule and the headline findings before reading variant results"
status: "Proposed"
priority: "High"
created: "2026-12-25"
last_updated: "2026-12-25"
category: "features"
owner: "Neil Lawrence"
dependencies: []
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "findings", "matching"]
---

# Task: Settle the matching rule and the headline findings

## Description

CIP-0003 open questions 7 to 9 change what "holds" and "not found" mean, so they
need answers before anyone reads the variant results. This task applies the
answers. It stays Proposed until they are recorded in the CIP.

- **Question 7:** headline findings and the temperature-0 primary run.
- **Question 8:** centroid matching (cut-off, centring, one-to-one).
- **Question 9:** findings that name several lenses or clusters.

## Acceptance Criteria

- [ ] Questions 7 to 9 are answered in CIP-0003, with the date and who decided.
- [ ] `findings.yml` and the CIP table agree with the primary run the variants share.
- [ ] `match_min_cosine` is set from free lens runs matched to run 0 in the primary run, with the similarities recorded.
- [ ] The report shows how many primary items share a match. The `match_vectors` docstring says `n_shared_matches` does this, but nothing computes it.
- [ ] The page shows the primary value it computed, not only `primary_text`.

## Related

- CIP: 0003 (open questions 7 to 9)
- Task: 2026-12-24_cip0003-gather-and-report

## Progress Updates

### 2026-12-25
Task created with Proposed status.
