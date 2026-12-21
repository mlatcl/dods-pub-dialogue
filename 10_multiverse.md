---
layout: referia
permalink: /10_multiverse/
# UI template: dods-ai-dialogue/11_multiverse.md (side_by_side, Store status, Save).
referia_config_version: 2
title: "Multiverse (600 configs)"
description: >
  Cartesian product of cluster k, prompt arms, lens runs, σ² rules,
  baselines, and cross-cutting thresholds (Bell et al. 2022).
date: 2026-12-21
seq: 100

inherit:
  directory: .
  filename: 08_temporal.md
  ignore:
    - viewer

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/10_multiverse
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

output:
  type: yaml
  filename: multiverse.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - multiverse_summary
    - multiverse_md
    - multiverse_notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Primary corpus grain stores inherited from `03_cluster`
      through `08_temporal`.

      **Assess.** Grid coverage of analysis choices.

      **Address.** Analysis-choice product (Bell et al. 2022 multiverse).

  - liquid: |
      ## Paper reconstruction

      600 configurations: (k ∈ {60,75,90} with A_current) ∪ (B_broader,
      C_no_decon at k=75), × five lens runs × four σ² rules × two
      baselines × three cross-cutting thresholds.

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 02_embed{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Save to create multiverse.yml{% endif %}`

      ## What this page is

      Expensive; run after the primary grain is stable (planned stay-C grid
      runner). **Save** persists multiverse parameters and notes to
      `multiverse.yml`.

# run_multiverse — planned stay-C grid runner (no hardcoded file paths in YAML).

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: ReloadButton
    field: reload_multiverse
    args:
      description: Reload multiverse
  - type: SaveButton

  - type: Section
    title: Multiverse parameters
    entries:
      - type: Text
        field: ks
        args:
          description: Cluster counts k (comma-separated)
      - type: Text
        field: prompts_at_k75
        args:
          description: Prompt variants evaluated at k=75
      - type: BoundedIntText
        field: mv_n_lens_runs
        args:
          description: Lens runs per configuration
          min: 1
          max: 25
      - type: Text
        field: mv_sigma2_rules
        args:
          description: Soft-assignment sigma2 rules
      - type: Text
        field: mv_baselines
        args:
          description: Fingerprint baseline weights
      - type: Text
        field: crosscut_thresholds
        args:
          description: Cross-cutting technology fractions

  - type: Section
    title: Multiverse notes
    entries:
      - type: Textarea
        field: multiverse_notes
        args:
          description: Multiverse notes
---

# Multiverse (600 configs)

Analysis-choice product. Expensive; run after the primary grain is stable.
