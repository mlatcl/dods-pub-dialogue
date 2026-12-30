---
layout: referia
permalink: /10_arms/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "Multiverse arms (one branch)"
description: >
  CIP-0003 Stage 1: the cheap analysis choices calculated inside this branch.
  One row per distinct result — fingerprints over free lens runs, σ² rules,
  baselines and AI comparisons; cross-cutting over thresholds; and the branch's distance and
  temporal results.
date: 2026-12-24
seq: 95

inherit:
  directory: .
  filename: 08_temporal.md
  ignore:
    - viewer

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/10_arms
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

output:
  type: yaml
  filename: multiverse_arms.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - multiverse_arms
    - n_fingerprint_arms
    - n_cross_cutting_arms
    - n_reference_arms
    - arms_parameters_used
    - arms_notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Everything inherited from `08_temporal` in this branch:
      cluster assignments, lens arms (`lenses.yml`), shared structure,
      document distance and temporal results. No LLM calls; no other
      branch's files. **Save** writes `_data/corpus/multiverse_arms.yml`.

      **Assess.** Fingerprints for free lens runs 1–{{ n_lens_runs }} ×
      σ² rules `{{ sigma2_rules }}` × baselines `{{ arm_baselines }}` × the three
      AI comparisons of `07_fingerprint`. The two baselines are the same
      calculation for the Data-only comparison, so it has one of them;
      cross-cutting at thresholds `{{ arm_crosscut_thresholds }}`. The
      headline grouping (run 0, constrained σ²) is written as the reference.

      **Address.** CIP-0003: `10_multiverse` gathers these rows across the
      primary run and the declared prompt-by-k variant branches.

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/10_arms/parameters.yml{% endif %}`

      **Upstream** `inherited from 08_temporal (codebook.parquet + lenses.yml + shared_structure.yml + document_distance.yml + ai_fingerprint.yml + temporal.yml)`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes _data/corpus/multiverse_arms.yml{% endif %}`

  - watch:
      - n_fingerprint_arms
      - n_cross_cutting_arms
      - n_reference_arms
      - arms_parameters_used
    liquid: |
      ## Arms in this branch

      {% if n_fingerprint_arms %}
      | Outcome | Rows |
      |---|---|
      | Fingerprint (free lens runs) | {{ n_fingerprint_arms }} |
      | Fingerprint reference (run 0) | {{ n_reference_arms }} |
      | Cross-cutting | {{ n_cross_cutting_arms }} |
      | Distance | 2 |
      | Temporal | 2 |

      {{ arms_parameters_used.n_reports }} reports in {{ arms_parameters_used.n_technologies }} domains are compared{% if arms_parameters_used.comparison_excluded_technologies.size > 0 %}; left out: {{ arms_parameters_used.comparison_excluded_technologies | join: ', ' }}{% endif %}.

      Branch: prompt `{{ arms_parameters_used.prompt }}`, k = {{ arms_parameters_used.k }}.
      {% elsif concern_temporal and concern_distance and concern_shared %}
      _Inputs loaded. Click **Compute arms** on the right, then **Save**._
      {% else %}
      _Prerequisite missing: run and save `/05_shared/`, `/06_distance/` and `/08_temporal/` first._
      {% endif %}

execute:
  - compute_arms

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: compute_arms
    args:
      grain: corpus
      description: Compute arms
      target: multiverse_arms
      compute:
        - function: compute_multiverse_arms
          field:
            - multiverse_arms
            - n_fingerprint_arms
            - n_cross_cutting_arms
            - n_reference_arms
            - arms_parameters_used
          refresh: true
          row_args:
            doc_ids: doc_ids
            technologies: technologies
            kinds: kinds
            cluster_ids: cluster_ids
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            soft_weight_arms: soft_weight_arms
            concern_lens_headline: concern_lens_headline
            benefit_lens_headline: benefit_lens_headline
            concern_lens_runs: concern_lens_runs
            benefit_lens_runs: benefit_lens_runs
            lens_arm_names: lens_arm_names
            concern_shared: concern_shared
            benefit_shared: benefit_shared
            concern_distance: concern_distance
            benefit_distance: benefit_distance
            concern_temporal: concern_temporal
            benefit_temporal: benefit_temporal
            prompt_variant: prompt_variant
            n_lens_runs: n_lens_runs
            sigma2_rules: sigma2_rules
            arm_baselines: arm_baselines
            arm_crosscut_thresholds: arm_crosscut_thresholds
            ai_label: ai_label
            data_label: data_label
            comparison_excluded_technologies: comparison_excluded_technologies

  - type: ReloadButton
    field: reload_arms
    args:
      description: Reload arms
  - type: SaveButton

  - type: Section
    title: Arm parameters
    entries:
      - type: Text
        field: arm_baselines
        args:
          description: Fingerprint baselines (comma-separated)
      - type: Text
        field: arm_crosscut_thresholds
        args:
          description: Cross-cutting thresholds (comma-separated)
      - type: Textarea
        field: arms_notes
        args:
          description: Arms notes

# CIP-0030 checks. 20 fingerprints × (2 + 2 + 1) baselines over the three
# comparisons × 2 kinds; 3 thresholds × 2 kinds.
checks:
  - name: fingerprint arms
    store: _data/corpus/multiverse_arms.yml
    measure: value
    column: n_fingerprint_arms
    expect: 200
    on_fail: stop
    source: "CIP-0005, section 5 (5 lens runs × 4 σ² rules × 5 comparison baselines, per kind)"

  - name: cross-cutting arms
    store: _data/corpus/multiverse_arms.yml
    measure: value
    column: n_cross_cutting_arms
    expect: 6
    on_fail: stop
    source: "CIP-0003 Stage 1 (3 thresholds, per kind)"

  - name: all arm rows
    store: _data/corpus/multiverse_arms.yml
    measure: items
    column: multiverse_arms
    expect: 220
    on_fail: stop
    source: "CIP-0005, section 5 (200 fingerprint + 10 reference + 6 cross-cutting + 2 distance + 2 temporal)"
---

# Multiverse arms (one branch)

Calculate the cheap analysis choices in this branch for CIP-0003.
