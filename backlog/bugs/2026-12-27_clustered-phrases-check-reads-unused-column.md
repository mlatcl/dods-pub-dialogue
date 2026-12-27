---
id: "2026-12-27_clustered-phrases-check-reads-unused-column"
title: "The clustered phrases check reads a column that no run writes"
status: "Proposed"
priority: "Medium"
created: "2026-12-27"
last_updated: "2026-12-27"
category: "bugs"
owner: "Neil Lawrence"
dependencies: []
related_cips: ["0003", "0004"]
tags: ["cip0003", "cip0004", "checks", "cluster"]
---

# Task: Make the clustered phrases check count the current clusters

## Description

The `clustered phrases` check in `03_cluster.md` reads `vq_n_phrases`. Only the
"Fit joint VQ codebook" button writes that column, and it is not in the stage's
`execute` list. A run therefore never updates it:

- In all 11 variants the column is empty, so the check fails with "value None is
  not a number" and has never measured anything.
- In the primary run it holds 36,765, left by an earlier joint fit.

The length of `cluster_ids` gives the real count, and equals the sum of the
concern and benefit cluster sizes. The check expects 27,199 ± 20%, about 21,759
to 32,639.

| Branches | Clustered phrases | Within range |
|---|---|---|
| Primary, `k60`, `k90`, `k105` | 41,035 | No |
| `prompt_b` and its k variants | 32,102 | Yes |
| `prompt_c` and its k variants | 32,542 | Yes |

No results are affected. Stages 04 to 10 use the per-kind clusters.

The failure was accepted in `prompt_c`'s run record because the count was
"outside the write-up's v19 expect". The count was in fact missing, and the real
one is within range.

## Acceptance Criteria

- [ ] The check measures the phrases clustered by the run that it checks.
- [ ] The owner has decided whether to re-base the expected 27,199.
- [ ] The variants are current after the change, or the reruns needed are recorded.

## Implementation Notes

- `measure: items` with `column: cluster_ids` gives the count. The neighbouring
  cluster checks already use `items`.
- Check first whether editing `03_cluster.md` marks the variants out of date.
- Leave earlier run records as they are.

## Related

- CIP: 0003, 0004
- `2026-12-24_cip0003-full-variant-runs` first noted the null value and the plan
  to re-base the `expect` values.
- `2026-12-26_cip0003-prompt-c-extract-failed`

## Progress Updates

### 2026-12-27
Task created. The check is unchanged.
