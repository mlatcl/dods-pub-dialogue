---
id: "2026-12-24_cip0003-declare-variants"
title: "Declare the four multiverse variants"
status: "Proposed"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-24"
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

- [ ] `variants.yml` declares the four variants with the parameter each one changes.
- [ ] `ks` and `prompts_at_k75` are removed from `_data/10_multiverse/parameters.yml` and nothing still reads them.
- [ ] Each variant folder resolves its inherited stages without LLM calls (dry run).

## Related

- CIP: 0003 (`cip/cip0003.md`)
- referia CIP-002F

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status; ready once referia CIP-002F lands.
