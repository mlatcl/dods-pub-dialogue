---
id: "2026-12-25_cip0003-restate-findings"
title: "Restate the headline findings and set the match cut-off from the temperature-0 primary run"
status: "Completed"
priority: "High"
created: "2026-12-25"
last_updated: "2026-12-25"
category: "features"
owner: "Neil Lawrence"
dependencies: ["2026-12-25_cip0003-settle-matching-and-findings"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "findings", "matching"]
---

# Task: Restate the headline findings and set the match cut-off

## Description

CIP-0003 open question 7. The findings in the CIP and in
`_data/10_multiverse/findings.yml` come from the primary run of 2026-12-24.
Restate them from the temperature-0 run that the variants share, and set
`match_min_cosine` from the same run (question 8). The gather gives no verdict
until both are done.

This needs the primary run's `codebook.parquet`, `lenses.yml` and
`multiverse_arms.yml`, which are not in git. **Do it before reading any variant
result.**

## Steps

1. Run the primary to `10_arms`.
2. Open `/10_multiverse/` and press **Gather**. It works without the variants and fills "Primary run".
3. For each finding, copy the value now into `primary_value` and `primary_text`. If the direction or a cluster name has changed, change the finding and say so in the CIP. A finding cannot use a cluster name that two clusters share, because the page cannot tell which one is meant. Choose another cluster, or record that naming one by its number is needed.
4. Read "Choosing the cut-off". Set `match_min_cosine` between the similarities of matched and other pairs, and record both ranges in the CIP.
5. Gather again. No problem should mention a finding or the cut-off.

## Acceptance Criteria

- [x] The CIP table, `findings.yml` and `METHODS_MAP.md` give the temperature-0 values.
- [x] Every finding that changed direction or name since 2026-12-24 is listed in the CIP.
- [x] `match_min_cosine` is set, with the similarities it was chosen from.
- [x] Both were committed before the variant results were read.

## Related

- CIP: 0003 (open questions 7 and 8)

## Progress Updates

### 2026-12-25
Task created with Ready status.

### 2026-12-25
Status In Progress. Gathered the primary run only. Restated `findings.yml`, the CIP table and `METHODS_MAP.md` from that run. Replaced the missing cluster `Data Privacy and Transparency Concerns` with `Data Use and Sharing Concerns`. Set `match_min_cosine` to 0.52. Matched and unmatched similarities overlap; the ranges are in CIP-0003.

### 2026-12-25
Status Completed. Findings and `match_min_cosine` committed before any variant result was read.
