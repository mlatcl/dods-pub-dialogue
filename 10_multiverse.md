---
layout: referia
permalink: /10_multiverse/
# UI template: dods-ai-dialogue/11_multiverse.md (side_by_side, Store status, Save).
referia_config_version: 2
title: "Multiverse (600 configs)"
description: >
  Cartesian product of cluster k, prompt arms, lens runs, σ² rules,
  baselines, and cross-cutting thresholds (Bell et al. 2022).
date: 2026-12-17
seq: 100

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
  directory: _data/10_multiverse
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: yaml
  filename: pipeline.yml
  directory: _data/corpus
  index: id

output:
  type: yaml
  filename: multiverse.yml
  directory: _data/corpus
  index: config_id
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Primary grain stores from earlier stages.

      **Assess.** Grid coverage of analysis choices.

      **Address.** Analysis-choice product (Bell et al. 2022 multiverse).

  - liquid: |
      ## Paper reconstruction

      600 configurations: (k ∈ {60,75,90} with A_current) ∪ (B_broader,
      C_no_decon at k=75), × five lens runs × four σ² rules × two
      baselines × three cross-cutting thresholds.

  - liquid: |
      ## Store status

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Build / run multiverse grid{% endif %}`

      ## What this page is

      Expensive; run after the primary grain is stable. **Build / run
      multiverse grid** overwrites `multiverse.yml`. **Save** persists
      notes.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Multiverse
    entries:
      - type: PopulateButton
        field: _multiverse
        args:
          description: Build / run multiverse grid
          compute:
            function: run_multiverse
            field: multiverse_status
            refresh: true
            args:
              output_path: _data/corpus/multiverse.yml
            row_args:
              ks: ks
              prompts_at_k75: prompts_at_k75
              n_lens_runs: n_lens_runs
              sigma2_rules: sigma2_rules
              baselines: baselines
              crosscut_thresholds: crosscut_thresholds
      - type: ReloadButton
        field: _reload
        args:
          description: Reload multiverse
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Multiverse notes
---

# Multiverse (600 configs)

Analysis-choice product. Expensive; run after the primary grain is stable.
