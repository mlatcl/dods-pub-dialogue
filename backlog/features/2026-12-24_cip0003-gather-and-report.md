---
id: "2026-12-24_cip0003-gather-and-report"
title: "Gather the branches and report the multiverse in 10_multiverse"
status: "Ready"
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

- [ ] `10_arms` writes `multiverse_basis.parquet`: cluster labels and centroids, plus lens memberships for runs 0 to 5, for each kind.
- [ ] `10_multiverse` no longer inherits `08_temporal`, and carries `variants: primary_only`.
- [ ] Headline findings and their "Holds if" rules are in `_data/10_multiverse/findings.yml` before the variant runs finish.
- [ ] A missing or out-of-date branch gives "incomplete" and no percentages.
- [ ] Checks for five branches, and for each kind 200 fingerprint, 15 cross-cutting, 5 distance and 5 temporal results.
- [ ] Matching a branch to itself pairs every lens and cluster with itself at similarity 1.
- [ ] Expanding the results reproduces the 600 rows from `enumerate_multiverse_configs`.
- [ ] The report lists every headline finding from CIP-0003 with the fields above.

## Related

- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status. Can be built and tested on synthetic arms files before the variant runs.

### 2026-12-25
Moved to Ready after the Stage 2 design was recorded in CIP-0003. A trial of `yaml_directory` over the branch arms files found the files but failed to read them, because each file holds a list of records. The fix is in lynguine. The basis store, the freshness precompute and the primary-only marker were added to the design.
