---
layout: referia
permalink: /07_fingerprint/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "AI fingerprint"
description: >
  AI vs non-AI cluster and lens prominence gaps under technology-weighted,
  pooled, and document-weighted baselines, for three comparison groups.
date: 2026-12-21
seq: 70

inherit:
  directory: .
  filename: 06_distance.md
  ignore:
    - viewer

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/07_fingerprint
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

output:
  type: yaml
  filename: ai_fingerprint.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - concern_fingerprint
    - benefit_fingerprint
    - concern_comparisons
    - benefit_comparisons
    - fingerprint_parameters_used
    - comparison_lens_gap_table
    - concern_lens_gap_table
    - benefit_lens_gap_table
    - concern_cluster_gap_table
    - benefit_cluster_gap_table
    - lens_fingerprint_spec
    - cluster_fingerprint_spec
    - fingerprint_notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Phrase metadata, cluster assignments, and labels
      (`codebook.parquet`) plus framing-lens groupings and PPCA soft-weight
      arms (`lenses.yml`). **Save** writes
      `_data/corpus/ai_fingerprint.yml`.

      **Assess.** Baseline variants (`{{ baselines }}`), lens run (`{{ lens_run }}`,
      where `0` is headline and `1`–`5` are free runs), and PPCA softness rule
      (`{{ sigma2_rule }}`) characterise sensitivity of the AI vs non-AI gap.

      **Address.** Write-up question 2 (§5.2): what is distinctive about public
      views of `{{ ai_label }}` relative to other technologies? AI is compared
      with all other domains (the primary comparison), with those other than
      `{{ data_label }}`, and with `{{ data_label }}` only. All three are always
      reported together (CIP-0005).

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/07_fingerprint/parameters.yml{% endif %}`

      **Upstream** `inherited from 06_distance (codebook.parquet + lenses.yml + shared_structure.yml + document_distance.yml)`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes _data/corpus/ai_fingerprint.yml{% endif %}`

  - watch:
      - comparison_lens_gap_table
      - concern_comparisons
      - fingerprint_parameters_used
    liquid: |
      {% if comparison_lens_gap_table and comparison_lens_gap_table.size > 0 %}
      ## Three comparisons (AI minus comparison group, technology-weighted, pp)

      {{ fingerprint_parameters_used.n_reports }} reports in {{ fingerprint_parameters_used.n_technologies }} domains are compared{% if fingerprint_parameters_used.comparison_excluded_technologies.size > 0 %}; left out: {{ fingerprint_parameters_used.comparison_excluded_technologies | join: ', ' }}{% endif %}.

      | Kind | Framing lens | All other domains ({{ concern_comparisons.all_other.n_non_ai_reports }}) | Without {{ fingerprint_parameters_used.data_label }} ({{ concern_comparisons.excluding_data.n_non_ai_reports }}) | {{ fingerprint_parameters_used.data_label }} only ({{ concern_comparisons.data_only.n_non_ai_reports }}) |
      |---|---|---|---|---|
      {% for r in comparison_lens_gap_table %}| {{ r.kind }} | **{{ r.lens }}** | {{ r.all_other }} | {{ r.excluding_data }} | {{ r.data_only }} |
      {% endfor %}
      {% endif %}

  - watch:
      - concern_fingerprint
      - fingerprint_parameters_used
      - concern_lens_gap_table
      - benefit_lens_gap_table
    liquid: |
      ## Framing-lens prominence gaps (AI minus non-AI, pp)

      {% if concern_lens_gap_table and concern_lens_gap_table.size > 0 %}
      **Comparison:** `{{ concern_fingerprint.ai_label }}` ({{ concern_fingerprint.n_ai_reports }} reports) vs non-AI ({{ concern_fingerprint.n_non_ai_reports }} reports){% if fingerprint_parameters_used.sigma2_rule %} · lens run `{{ fingerprint_parameters_used.lens_run }}` · σ² rule `{{ fingerprint_parameters_used.sigma2_rule }}`{% endif %}.

      ### Concerns

      | Framing lens | AI (%) | Non-AI tech-wt (%) | Tech-wt gap (pp) | Pooled gap (pp) | Doc-wt gap (pp) | Direction |
      |---|---|---|---|---|---|---|
      {% for r in concern_lens_gap_table %}| **{{ r.lens }}** | {{ r.ai_pct }}% | {{ r.non_ai_tw_pct }}% | {{ r.tech_weighted_gap_pp }} | {{ r.pooled_gap_pp }} | {{ r.doc_weighted_gap_pp }} | {{ r.direction }} |
      {% endfor %}

      ### Benefits

      | Framing lens | AI (%) | Non-AI tech-wt (%) | Tech-wt gap (pp) | Pooled gap (pp) | Doc-wt gap (pp) | Direction |
      |---|---|---|---|---|---|---|
      {% for r in benefit_lens_gap_table %}| **{{ r.lens }}** | {{ r.ai_pct }}% | {{ r.non_ai_tw_pct }}% | {{ r.tech_weighted_gap_pp }} | {{ r.pooled_gap_pp }} | {{ r.doc_weighted_gap_pp }} | {{ r.direction }} |
      {% endfor %}
      {% elsif concern_soft_weights and benefit_soft_weights %}
      _Inputs loaded (`{{ cluster_ids | size }}` phrase assignments, `{{ concern_lens_names | size }}` concern lenses, `{{ benefit_lens_names | size }}` benefit lenses). Click **Compute AI fingerprint** on the right, then **Save**._
      {% else %}
      _Prerequisite missing in `_data/corpus/lenses.yml`: run **Group clusters into lenses (LLM)**, **Fit PPCA soft weights**, and **Save** on `/04_grain/` first._
      {% endif %}

  - type: PlotlyFigure
    field: lens_fingerprint_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/9

  - type: PlotlyFigure
    field: cluster_fingerprint_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/9

  - watch:
      - concern_cluster_gap_table
      - benefit_cluster_gap_table
    liquid: |
      {% if concern_cluster_gap_table and concern_cluster_gap_table.size > 0 %}
      ## Cluster-level prominence gaps (ordered by tech-weighted gap)

      ### Concerns ({{ concern_cluster_gap_table | size }} clusters)

      | ID | Cluster | Phrases | AI (%) | Non-AI tech-wt (%) | Tech-wt gap (pp) | Pooled gap (pp) | Doc-wt gap (pp) |
      |---|---|---|---|---|---|---|---|
      {% for r in concern_cluster_gap_table %}| {{ r.cluster_id }} | **{{ r.label }}** | {{ r.n_phrases }} | {{ r.ai_pct }}% | {{ r.non_ai_tw_pct }}% | {{ r.tech_weighted_gap_pp }} | {{ r.pooled_gap_pp }} | {{ r.doc_weighted_gap_pp }} |
      {% endfor %}

      ### Benefits ({{ benefit_cluster_gap_table | size }} clusters)

      | ID | Cluster | Phrases | AI (%) | Non-AI tech-wt (%) | Tech-wt gap (pp) | Pooled gap (pp) | Doc-wt gap (pp) |
      |---|---|---|---|---|---|---|---|
      {% for r in benefit_cluster_gap_table %}| {{ r.cluster_id }} | **{{ r.label }}** | {{ r.n_phrases }} | {{ r.ai_pct }}% | {{ r.non_ai_tw_pct }}% | {{ r.tech_weighted_gap_pp }} | {{ r.pooled_gap_pp }} | {{ r.doc_weighted_gap_pp }} |
      {% endfor %}
      {% endif %}

execute:
  - compute_fingerprint

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: compute_fingerprint
    args:
      grain: corpus
      description: Compute AI fingerprint
      target: lens_fingerprint_spec
      compute:
        - function: compute_ai_fingerprint
          field:
            - concern_fingerprint
            - benefit_fingerprint
            - concern_comparisons
            - benefit_comparisons
            - fingerprint_parameters_used
          refresh: true
          row_args:
            doc_ids: doc_ids
            technologies: technologies
            kinds: kinds
            cluster_ids: cluster_ids
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            concern_lens_names: concern_lens_names
            benefit_lens_names: benefit_lens_names
            concern_soft_weights: concern_soft_weights
            benefit_soft_weights: benefit_soft_weights
            baselines: baselines
            ai_label: ai_label
            lens_run: lens_run
            sigma2_rule: sigma2_rule
            soft_weight_arms: soft_weight_arms
            concern_lens_headline: concern_lens_headline
            benefit_lens_headline: benefit_lens_headline
            concern_lens_runs: concern_lens_runs
            benefit_lens_runs: benefit_lens_runs
            lens_arm_names: lens_arm_names
            data_label: data_label
            comparison_excluded_technologies: comparison_excluded_technologies
        - function: ai_fingerprint_views
          field:
            - comparison_lens_gap_table
            - concern_lens_gap_table
            - benefit_lens_gap_table
            - concern_cluster_gap_table
            - benefit_cluster_gap_table
            - lens_fingerprint_spec
            - cluster_fingerprint_spec
          refresh: true
          row_args:
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            concern_sizes: concern_sizes
            benefit_sizes: benefit_sizes
            concern_fingerprint: concern_fingerprint
            benefit_fingerprint: benefit_fingerprint
            concern_comparisons: concern_comparisons
            benefit_comparisons: benefit_comparisons

  - type: ReloadButton
    field: reload_fingerprint
    args:
      description: Reload fingerprint
  - type: SaveButton

  - type: Section
    title: AI fingerprint parameters
    entries:
      - type: BoundedIntText
        field: lens_run
        args:
          description: Framing-lens run (0 = headline, 1–5 = free runs)
          min: 0
          max: 20
      - type: Dropdown
        field: sigma2_rule
        args:
          description: PPCA softness rule (σ²)
          options:
            - constrained
            - harder
            - softer
            - hard
      - type: Text
        field: baselines
        args:
          description: Baselines (comma-separated)
      - type: Text
        field: ai_label
        args:
          description: Target technology label
      - type: Text
        field: data_label
        args:
          description: Domain set apart in the supplementary comparisons
      - type: Textarea
        field: fingerprint_notes
        args:
          description: Fingerprint notes
---

# AI fingerprint

Address question 2 from the write-up.
