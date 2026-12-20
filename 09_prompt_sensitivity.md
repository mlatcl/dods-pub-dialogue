---
layout: referia
permalink: /09_prompt_sensitivity/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "Prompt sensitivity"
description: >
  Stratified sample of chunks under A_current / B_broader / C_no_decon;
  pairwise agreement on whether a chunk yields phrases.
date: 2026-12-17
seq: 90

display:
  layout: side_by_side

constants:
  type: yaml
  directory: _data/corpus
  filename: constants.yml
  index: index
  select: pub-dialogue-v1

parameters:
  type: yaml
  directory: _data/09_prompt_sensitivity
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: yaml
  filename: chunks.yml
  directory: _data/corpus
  index: unit_id

output:
  type: yaml
  filename: prompt_sensitivity.yml
  directory: _data/corpus
  index: variant_pair
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Chunks + extract prompts from `02_extract` parameters.

      **Assess.** Pairwise agreement across prompt variants.

      **Address.** Robustness of the extract question to prompt wording.

  - liquid: |
      ## Paper reconstruction

      > Prompt sensitivity: … Variant A … B … C … Prompt-sensitivity on
      > 198 chunks shows high pairwise agreement … (about 0.90–0.92 …).

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 01_chunk Save{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Run prompt sensitivity{% endif %}`

      ## What this page is

      Sampled re-extract under A/B/C. **Run prompt sensitivity**
      overwrites `prompt_sensitivity.yml`. **Save** persists notes.
      {% if store_status.llm_diskcache.exists %}
      **LLM diskcache** `{{ store_status.llm_diskcache.path }}` — {{ store_status.llm_diskcache.label }}
      {% endif %}

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Prompt sensitivity
    entries:
      - type: PopulateButton
        field: _prompt_sens
        args:
          description: Run prompt sensitivity
          compute:
            function: run_prompt_sensitivity
            field: prompt_sens_status
            refresh: true
            args:
              chunks_path: _data/corpus/chunks.yml
              parameters_path: _data/02_extract/parameters.yml
              output_path: _data/corpus/prompt_sensitivity.yml
            row_args:
              sample_n: sample_n
              variants: variants
              stratified: stratified
      - type: ReloadButton
        field: _reload
        args:
          description: Reload prompt sensitivity
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Prompt-sensitivity notes
---

# Prompt sensitivity

Compares extraction prompt variants on a stratified chunk sample.
