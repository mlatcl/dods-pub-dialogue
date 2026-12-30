---
id: "2026-12-30_corpus-sensitivity-label-lengths"
title: "11_corpus_sensitivity always stops on its labels"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "bugs"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
related_cips: ["0005"]
tags: ["cip0005", "sensitivity"]
---

# Task: 11_corpus_sensitivity always stops on its labels

## Description

`run_corpus_sensitivity` passes the list of unique reports to `build_doc_labels` together with `technologies`, which has one label per phrase. The lengths differ, so the function raises "requires either series metadata columns ... or per-record technologies" whenever the page supplies its inherited columns. The stage has no saved output. The existing test did not catch it because it passes `meta_names` instead.

Found while adding the CIP-0005 exclusion, which this stage needs.

## Acceptance Criteria

- [x] The stage computes from the per-phrase columns that its page passes.
- [x] A test calls it the way the page does.

## Related

- CIP: 0005 (`cip/cip0005.md`)

## Progress Updates

### 2026-12-30
Task created on `cip0005-final-corpus` after CIP-0005 was accepted.
Implemented with tests; the live stores have not been changed.
