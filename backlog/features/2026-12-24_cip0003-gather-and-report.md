---
id: "2026-12-24_cip0003-gather-and-report"
title: "Gather the branches and report the multiverse in 10_multiverse"
status: "In Progress"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-25"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-24_cip0003-arms-stage"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "reporting"]
---

# Task: Gather the branches and report the multiverse in 10_multiverse

## Description

Give `10_multiverse` declared, read-only directory inputs for the five `multiverse_arms.yml` files and the five `multiverse_basis.parquet` files, and write `multiverse.yml`. Match lenses and clusters to the primary run by centroid cosine similarity, reporting match quality and counting unmatched items as "not found". For each headline finding in CIP-0003, report the primary estimate, the range, the share of its distinct results in which it holds (out of 200, 10, 15 or 5; no cut-off), the choice that moves it most, and the configurations where it reverses or is not found.

The design is in CIP-0003, "Stage 2: gather" (decided 2026-12-25).

## Infrastructure this depends on

These belong in lynguine and referia, each under its own CIP:

- **lynguine:** the directory reader gives one row per record for files holding a list of records, and a new `parquet_directory` input type uses the same per-row source fields.
- **referia:** a `variant_status` precompute, giving freshness for each declared variant.
- **referia:** a `variants: primary_only` stage marker, so variant folders link the stage instead of owning it, and `run --variant` refuses to run it.

## Acceptance Criteria

- [x] No basis store: the gather reads `codebook.parquet` and `lenses.yml` of each branch directly (decided 2026-12-25).
- [x] `10_multiverse` no longer inherits `08_temporal`, and carries `variants: primary_only`.
- [x] Headline findings and their "Holds if" rules are in `_data/10_multiverse/findings.yml` before the variant runs finish.
- [x] A missing or out-of-date branch gives "incomplete" and no percentages.
- [x] Checks for five branches, and 400 fingerprint, 30 cross-cutting, 10 distance and 10 temporal results across the two kinds.
- [x] Matching a branch to itself pairs every lens and cluster with itself at similarity 1.
- [x] Expanding the results reproduces the 600 rows from `enumerate_multiverse_configs`.
- [ ] The page loads and gathers on real branches (needs lynguine CIP-0036 and CIP-0037).
- [ ] The report lists every headline finding from CIP-0003 with the fields above.

## Related

- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status. Can be built and tested on synthetic arms files before the variant runs.

### 2026-12-25 (matching and findings)
CIP-0003 questions 7 to 9 are answered and applied: centred one-to-one matching, one finding per lens or cluster, and no verdict until the findings match the primary run and the cut-off is set. The remaining step before reading results is 2026-12-25_cip0003-restate-findings.

### 2026-12-25 (five synthetic branches)
Running the page on five branches written by the real stages failed, and showed that it could call one branch a complete multiverse. The faults and fixes are in 2026-12-25_cip0003-gather-fails-on-real-stores and 2026-12-25_cip0003-variants-never-current. The matching rule and the findings still need decisions before results are read: see 2026-12-25_cip0003-settle-matching-and-findings.

### 2026-12-25 (implementation)
Status In Progress. Gather logic, candidates, findings and tests are done (130 tests pass). The page is rewritten as a primary-only gather over one hstack input (arms leading, `payload_field: lens_rows` for `lenses.yml`, `parquet_directory` for the codebook, output `select: corpus`). With lynguine main it loads, populates (incomplete, as no variants exist yet) and saves; the full-pipeline test skips the page only while the installed lynguine lacks the two readers. Open: sign-off on the "moves it most" definition, calibration of `match_min_cosine`, and a run on real branches.

### 2026-12-25
Moved to Ready after the Stage 2 design was recorded in CIP-0003. A trial of `yaml_directory` over the branch arms files found the files but failed to read them, because each file holds a list of records. The fix is in lynguine. The basis store, the freshness precompute and the primary-only marker were added to the design.
