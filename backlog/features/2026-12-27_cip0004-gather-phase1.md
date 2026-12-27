---
id: "2026-12-27_cip0004-gather-phase1"
title: "Gather the 3 by 3 prompt-by-k grid"
status: "Completed"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-27_cip0004-run-phase1-branches"]
related_cips: ["0004"]
tags: ["cip0004", "multiverse", "gather"]
---

# Task: Gather the 3 by 3 prompt-by-k grid

## Description

Point the `10_multiverse` checks, tests and gather at nine branches, then gather and report the 3 × 3 results against the existing headline findings.

## Acceptance Criteria

- [x] Gather expected counts for nine branches match `expected_counts`.
- [x] A missing or out-of-date new branch makes the gather incomplete.
- [x] The phase 1 gather is reported against the current headline findings.

## Related

- CIP: 0004 (`cip/cip0004.md`)

## Progress Updates

### 2026-12-27
Task created on `cip0004-prompt-k-grid` after CIP-0004 was accepted.

### 2026-12-27
Page checks, README and tests now expect nine branches. Status In Progress.

### 2026-12-27
Live gather `run-20261227T080317Z-92950-dd55` completed: 9/720/54/18/18, gather complete 0. Findings reported in CIP-0004 as shares of each outcome's configurations. Status Completed.
