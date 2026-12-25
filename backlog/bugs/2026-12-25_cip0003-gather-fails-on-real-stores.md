---
id: "2026-12-25_cip0003-gather-fails-on-real-stores"
title: "10_multiverse fails on real branches, or reports a complete multiverse from one branch"
status: "Completed"
priority: "High"
created: "2026-12-25"
last_updated: "2026-12-25"
category: "bugs"
owner: "Neil Lawrence"
dependencies: []
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "gather"]
---

# Task: Make the gather work on the stores the stages write

## Description

The gather's tests call the compute with hand-made arguments, and the page test
has only the primary branch. Running the page on five synthetic branches, each
produced by the real stages, shows five faults. Each one hides the next.

1. **Labels.** `parquet_directory` returns array cells as numpy arrays. `_labels`
   does `raw or []`, which raises `The truth value of an array ... is ambiguous`.
2. **Arms.** `multiverse_arms.yml` holds one record per branch with the 94 rows
   under `multiverse_arms`. The gather indexes the record as if it were a row and
   finds 0 results.
3. **Inputs not passed.** The page gives the compute only `column_args`. The
   variant status, the headline findings and the page parameters are never passed,
   so the compute uses its defaults.
4. **False "complete".** With no variant status, the gather expects the primary
   run only. Once faults 1 and 2 are fixed it reports `multiverse_complete: true`
   from 1 branch of 5 with no findings. The `branches` check stops
   `referia run`, but the page shows "Complete".
5. **No recompute.** The button skips filled targets and its steps lack
   `refresh: true`. After `k90`'s arms file is deleted, running the stage again
   passes every check on the old result.

## Acceptance Criteria

- [x] Five branches written by the real stages gather to 400 fingerprint, 30 cross-cutting, 10 distance and 10 temporal results, with every headline finding evaluated and all checks passing.
- [x] The status, findings and page parameters reach the compute.
- [x] Without a variant status or without findings, the gather is incomplete and says why.
- [x] Running the stage again always recomputes it. A branch that has gone missing makes it incomplete.
- [x] The unit tests use the shapes the stores have.

## Related

- CIP: 0003 (Stage 2)
- Task: 2026-12-24_cip0003-gather-and-report
- PRs: #15 (gather page)

## Progress Updates

### 2026-12-25
Task created from a synthetic five-branch run.

Fixed. `_labels` accepts arrays, `_arms_rows` reads the nested rows, and the
page passes its status, findings and parameters. `completeness` treats a missing
status or missing findings as a problem. The button sets `skip_filled: false`
and both steps set `refresh: true`. `tests/test_cip0003_five_branches.py` runs
the study's stages, variant folders and gather page with a synthetic corpus and
made-up LLM replies. It takes about 40 seconds and needs the referia fix in
2026-12-25_cip002f-owned-parameters-linked.
