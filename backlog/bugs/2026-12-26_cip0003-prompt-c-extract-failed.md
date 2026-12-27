---
id: "2026-12-26_cip0003-prompt-c-extract-failed"
title: "prompt_c extract failed every row overnight; rerun after the referia cache-path fix"
status: "Completed"
priority: "High"
created: "2026-12-26"
last_updated: "2026-12-27"
category: "bugs"
owner: "Neil Lawrence"
dependencies: ["referia 2026-12-26_llm-cache-relative-path"]
related_cips: ["0003"]
tags: ["cip0003", "prompt_c", "extract"]
---

# Task: Rerun prompt_c extract after the LLM cache-path fix

## Description

The overnight CIP-0003 `--all-variants` run finished `k60`, `k90`, and
`prompt_b` through `10_arms`. `prompt_c` then failed in `02_extract`:
all 12,172 concern rows and all 12,172 benefit rows failed with
`OperationalError: unable to open database file`. The cause is referia
CIP-0033: the LLM cache path stayed relative after the `prompt_b`
chdir. `prompt_c` extracts on disk are empty. Gather has not run.

## Acceptance Criteria

- [x] Referia CIP-0033 is in the environment that runs the study
- [x] `prompt_c` completes from `02_extract` through `10_arms`, with
      checks passing or acceptances recorded
- [x] `10_multiverse` gather runs after the variants are current

## Implementation Notes

- Do not launch the rerun until the owner asks
- `prompt_c` `_data/corpus/extracts.parquet` currently has null extract
  fields on every row

## Related

- CIP: 0003
- Referia CIP: 0033, 0034
- Referia CoE: `2026-12-26_variant-llm-cache-relative-path`

## Progress Updates

### 2026-12-26

Task created after the overnight `prompt_c` failure was recovered from
saved CLI stdout.

The study venv imports referia from `~/lawrennd/referia` as an editable
install. CIP-0033 is Implemented on branch
`cip0033-0034-cache-and-run-errors`. The `prompt_c` rerun still waits
until the owner asks.

### 2026-12-27
Rerun complete. `run-20261226T093316Z-79770-6dd1` ran `prompt_c` from
`02_extract` through `10_arms` on 2026-12-26. All 12,172 units have extracts,
with 22,337 concerns and 10,205 benefits. Two failed checks were accepted in the
run record: `benefit phrases` and `clustered phrases`. The second never measured
a count; see `2026-12-27_clustered-phrases-check-reads-unused-column`.

The `10_multiverse` gather (`run-20261227T083046Z-11491-4e46`) completed on
2026-12-27 with every check passing, over the primary run and 11 current
variants. Status Completed.
