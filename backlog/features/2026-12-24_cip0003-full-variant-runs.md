---
id: "2026-12-24_cip0003-full-variant-runs"
title: "Run the four variants on the full corpus"
status: "In Progress"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-25"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-24_cip0003-subset-trial"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "cost"]
---

# Task: Run the four variants on the full corpus

## Description

After the cost from the subset trial has been reviewed and approved, run all four variants on the full corpus. Prompts B and C each need a full extraction (about 22,500 calls each) and new embeddings; cluster labelling adds about 600 calls and lens grouping at least 48.

## Acceptance Criteria

- [x] Cost approved by the owner before the runs start (2026-12-25).
- [ ] All four variants complete, with stage checks passing or acceptances recorded in their run records.
- [ ] Each variant's `multiverse_arms.yml` is current.

## Related

- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status.

### 2026-12-25
In Progress. Cost approved by the owner on 2026-12-25 on the basis of about $0.0001 per extraction call (about $2-3 per full extraction) with the subset trial left incomplete (see its task).

Prompt A was re-extracted at temperature 0 (12,172 units) before the variants, because only about 930 of the earlier units had been run at temperature 0 (the rest used vongole's default of 0.2). Backups are in `_backup/2026-12-25_before-temp0/`. Counts moved a little (concerns 6,380 to 6,470; benefits 4,042 to 4,111). The stage checks' `expect` values come from the 2026-12-17 write-up and no longer match the corpus, so prompt A continues with the phrase and cluster checks accepted, and the `expect` values are to be re-based on the temperature-0 counts afterwards (the `clustered phrases` check also returns null and needs fixing). Overnight script: `overnight.zsh` (prompt A from `02_embed`, then `prompt_b`, `prompt_c`, `k60`, `k90`, each with its own accepts).

Criteria stay open until the runs finish.
