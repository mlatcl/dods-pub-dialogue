---
id: "2026-12-24_cip0003-subset-trial"
title: "Trial the variants on a subset of reports"
status: "In Progress"
priority: "High"
created: "2026-12-24"
last_updated: "2026-12-25"
owner: "Neil Lawrence"
github_issue: ""
dependencies: ["2026-12-24_cip0003-arms-stage", "2026-12-24_cip0003-declare-variants"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "trial", "cost"]
---

# Task: Trial the variants on a subset of reports

## Description

Run all four variants end to end on a small subset of reports, including both alternative prompts, before spending on the full corpus. Measure calls and cost per report so the full runs can be budgeted, and check that `10_arms` and the gathering step work across variant folders.

## Acceptance Criteria

- [ ] Every variant completes on the subset, with its run record written.
- [ ] Calls and cost per report are recorded for prompts B and C, with a projection for the full corpus.
- [ ] `10_multiverse` reads the subset's five arms files (tests whether `yaml_directory` can read variant folders).

## Related

- CIP: 0003 (`cip/cip0003.md`)

## Progress Updates

### 2026-12-24
Task created from accepted CIP-0003 with Proposed status.

### 2026-12-25
Partly done, in `~/mlatcl/dods-pub-dialogue-trial` (5 reports, 681 extraction units). The primary pipeline ran end to end (run `run-20261225T015356Z-81625-efc3`, completed) after five failed attempts. The attempts exposed a missing `--candidate-path _compute` and an unregistered `llm_extract_variant` that referia hid behind check failures (referia #167, now merged).

Not done: the variants (`prompt_b`, `prompt_c`, `k60`, `k90`) were not run on the subset, so no per-report cost for prompts B and C was measured, and `10_multiverse` has not read variant folders. The only cost evidence is about $0.0001 per extraction call (gpt-4o-mini) and about 8 minutes for 681 units. The owner decided to go to the full runs without finishing this trial; the full variant runs are therefore the first test of the variant folders. Remaining criteria are left open.
