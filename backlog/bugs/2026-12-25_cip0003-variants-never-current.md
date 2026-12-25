---
id: "2026-12-25_cip0003-variants-never-current"
title: "Variants run to 10_arms are never current, so the multiverse is never complete"
status: "Completed"
priority: "High"
created: "2026-12-25"
last_updated: "2026-12-25"
category: "bugs"
owner: "Neil Lawrence"
dependencies: ["referia 2026-12-25_cip002f-owned-parameters-linked"]
related_cips: ["0003"]
tags: ["cip0003", "multiverse", "variants"]
---

# Task: Mark the sensitivity pages primary-only

## Description

`09_prompt_sensitivity` and `11_corpus_sensitivity` inherit `08_temporal`, so
every variant owns them. Variant runs stop at `10_arms`, so referia reports:

```
k60  out_of_date  ['09_prompt_sensitivity: not run', '11_corpus_sensitivity: not run']
```

The gather needs every variant to be `current`, so it can never be complete.

Both pages are sensitivity checks on the primary run (CIP-0003, open question 6,
for the Data split). Neither is a multiverse axis, and neither has an `execute` list.

## Acceptance Criteria

- [x] Both pages carry `variants: primary_only`.
- [x] Each declared variant owns its first changed stage through `10_arms`, and nothing after.
- [x] A variant run to `10_arms` is `current`.

## Related

- CIP: 0003; referia CIP-0032 (`primary_only`)

## Progress Updates

### 2026-12-25
Task created. In a variant folder that has already run, referia versions without
2026-12-25_cip002f-changed-settings-marked-current drop every freshness record
when the owned stages change. Update referia before rebuilding such a folder.

Fixed. Both pages carry `variants: primary_only`. `tests/test_cip0003_variants.py`
checks that every declared variant owns nothing after `10_arms`, and
`tests/test_cip0003_five_branches.py` that variants run to `10_arms` are `current`.
