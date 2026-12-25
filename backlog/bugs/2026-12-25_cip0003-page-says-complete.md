---
id: "2026-12-25_cip0003-page-says-complete"
title: "10_multiverse shows Complete when the gather is incomplete"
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

# Task: Show an incomplete gather as incomplete

## Description

The page tests `{% if multiverse_complete %}`. A stored `false` loads as
`numpy.False_`, and Liquid counts everything except its own `false` and `nil` as
true. An incomplete gather therefore says "Complete" above its list of problems,
and shows the findings table. `{% if multiverse_complete == true %}` fails the
other way: `numpy.True_` does not equal `true` either.

The stored value and the stage checks are right. Only the page is wrong.

## Acceptance Criteria

- [x] An incomplete gather shows "Not a verdict" and withholds the findings table.
- [x] A complete gather shows its counts and the table.
- [x] Both are tested on the rendered page.

## Implementation Notes

The page compares the value as text. This is a workaround: any referia page that
tests a stored boolean in Liquid has the same fault, so the values should become
plain booleans before a template sees them. That needs its own task in referia or
lynguine.

## Related

- CIP: 0003
- PRs: #15 (gather page)

## Progress Updates

### 2026-12-25
Task created. Found by looking at the rendered page.

Fixed on the page. `tests/test_cip0003_five_branches.py` reads the rendered text
of an incomplete and of a complete gather. The task in referia or lynguine is not
created yet.
