---
id: "2026-12-24_cip0003-full-variant-runs"
title: "Run the four variants on the full corpus"
status: "Proposed"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-24"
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

- [ ] Cost approved by the owner before the runs start.
- [ ] All four variants complete, with stage checks passing or acceptances recorded in their run records.
- [ ] Each variant's `multiverse_arms.yml` is current.

## Related

- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status.
