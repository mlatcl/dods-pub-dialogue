---
id: "2026-12-31_cip0005-restate-findings"
title: "Restate the headline findings from the 73-report primary run"
status: "In Progress"
priority: "High"
created: "2026-12-31"
last_updated: "2026-12-31"
category: "features"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-31_cip0005-embed-keeps-old-phrases"]
related_cips: ["0005", "0003"]
tags: ["cip0005", "multiverse", "findings", "matching"]
---

# Task: Restate the headline findings from the 73-report primary run

## Description

CIP-0005 step 6. The findings in `_data/10_multiverse/findings.yml` describe the earlier 71 reports and labels, and several no longer hold. Restate them, and reset `match_min_cosine`, from the primary run on 73 reports. Do this before any variant is run.

## Acceptance Criteria

- [x] `findings.yml`, CIP-0005, `README.md` and `METHODS_MAP.md` give the values of the new primary run.
- [x] The rule for choosing lenses and clusters is written down.
- [x] Every finding removed, added or reversed is listed in the CIP with its old and new values.
- [x] `match_min_cosine` is set, with the similarities it was chosen from.
- [ ] The findings are agreed before a variant is run.

## Related

- CIP: 0005 ("Headline findings"), 0003 (questions 4, 7, 8 and 9)

## Progress Updates

### 2026-12-31
Task created with status In Progress. Findings, cut-off and documents drafted for review.
