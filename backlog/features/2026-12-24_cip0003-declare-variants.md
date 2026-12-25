---
id: "2026-12-24_cip0003-declare-variants"
title: "Declare the four multiverse variants"
status: "Completed"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-25"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["referia CIP-002F (variant folders)"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "variants"]
---

# Task: Declare the four multiverse variants

## Description

Declare the four branches beside the primary run in `variants.yml`: k = 60, k = 90, prompt `B_broader` at k = 75 and prompt `C_no_decon` at k = 75. Retire `ks` and `prompts_at_k75` from `10_multiverse` parameters so the grid is defined in one place. Waits on referia CIP-002F, which provides variant folders.

## Acceptance Criteria

- [x] `variants.yml` declares the four variants with the parameter each one changes.
- [x] `ks` and `prompts_at_k75` are removed from `_data/10_multiverse/parameters.yml` and nothing still reads them.
- [x] Each variant folder resolves its inherited stages without LLM calls (dry run).

## Related

- CIP: 0003 (`cip/cip0003.md`)
- referia CIP-002F

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status; ready once referia CIP-002F lands.

### 2026-12-25
Completed. `_data/10_multiverse/variants.yml` declares k60, k90, prompt_b and prompt_c, and `_variants/` is git-ignored. `ks` and `prompts_at_k75` are gone from the parameters and the page; `analysis/multiverse.py` now builds the five representations from the primary run plus `variants.yml`, still giving 600 configurations. `tests/test_cip0003_variants.py` checks the declarations against referia, then builds each variant folder from a synthetic workspace and opens its first changed stage with the runner's opener: the variant value is read, inherited values come from the primary run, and no LLM is called.

Each variant owns every stage after its first change, including `09_prompt_sensitivity`, `10_multiverse` and `11_corpus_sensitivity`; the variant runs should stop at `10_arms`.
