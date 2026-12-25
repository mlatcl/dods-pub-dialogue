---
layout: referia
permalink: /09_prompt_sensitivity/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "Prompt sensitivity"
description: >
  Stratified sample of chunks under A_current / B_broader / C_no_decon;
  pairwise agreement on whether a chunk yields phrases.
date: 2026-12-21
seq: 90

inherit:
  directory: .
  filename: 08_temporal.md
  ignore:
    - viewer

# A check on the primary run, not a multiverse axis: variants do not own it (CIP-0003).
variants: primary_only

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/09_prompt_sensitivity
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

# CIP-0024 Class B — read-only chunk store declared for pipeline topology discovery
# (never use `series:` here, as lynguine treats `series` as a writable output partition).
chunks:
  type: yaml
  directory: _data/corpus
  filename: chunks.yml
  index: unit_id

output:
  type: yaml
  filename: prompt_sensitivity.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - prompt_sensitivity_table
    - prompt_sensitivity_notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Corpus grain inherited from `08_temporal` + chunk store
      (`_data/corpus/chunks.yml` via `series`).

      **Assess.** Pairwise agreement across prompt variants.

      **Address.** Robustness of the extract question to prompt wording.

  - liquid: |
      ## Paper reconstruction

      > Prompt sensitivity: … Variant A … B … C … Prompt-sensitivity on
      > 198 chunks shows high pairwise agreement … (about 0.90–0.92 …).

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 02_embed{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Save to create prompt_sensitivity.yml{% endif %}`

      ## What this page is

      Sampled re-extract under A/B/C (planned stay-C runner over the `series`
      chunk store). **Save** persists parameters and notes to
      `prompt_sensitivity.yml`.
      {% if store_status.llm_diskcache.exists %}
      **LLM diskcache** `{{ store_status.llm_diskcache.path }}` — {{ store_status.llm_diskcache.label }}
      {% endif %}

# run_prompt_sensitivity — planned stay-C runner (no hardcoded file paths in YAML).

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: ReloadButton
    field: reload_prompt_sensitivity
    args:
      description: Reload prompt sensitivity
  - type: SaveButton

  - type: Section
    title: Prompt-sensitivity parameters
    entries:
      - type: BoundedIntText
        field: sample_n
        args:
          description: Sampled chunk count
          min: 1
          max: 5000
      - type: Text
        field: variants
        args:
          description: Prompt variants (comma-separated)
      - type: Checkbox
        field: stratified
        args:
          description: Stratify sample across technologies

  - type: Section
    title: Prompt-sensitivity notes
    entries:
      - type: Textarea
        field: prompt_sensitivity_notes
        args:
          description: Prompt-sensitivity notes
---

# Prompt sensitivity

Compares extraction prompt variants on a stratified chunk sample.
