---
layout: referia
permalink: /07_fingerprint/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "AI fingerprint"
description: >
  AI vs non-AI cluster and lens prominence gaps under technology-weighted,
  pooled, and document-weighted baselines.
date: 2026-12-21
seq: 70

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
  directory: _data/07_fingerprint
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: parquet
  filename: records.parquet
  directory: _data/corpus
  index: Name
  columns:
    - doc_ids
    - technologies
    - kinds

data:
  type: hstack
  index: Name
  specifications:
    - type: parquet
      filename: codebook.parquet
      directory: _data/corpus
      index: Name
      strict_columns: false
      columns:
        - cluster_ids
        - concern_labels
        - benefit_labels
        - concern_sizes
        - benefit_sizes
    - type: yaml
      filename: lenses.yml
      directory: _data/corpus
      index: Name
      strict_columns: false
      columns:
        - concern_lens_names
        - benefit_lens_names
        - concern_soft_weights
        - benefit_soft_weights

output:
  type: yaml
  filename: ai_fingerprint.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - concern_fingerprint
    - benefit_fingerprint
    - fingerprint_parameters_used
    - concern_lens_gap_table
    - benefit_lens_gap_table
    - concern_cluster_gap_table
    - benefit_cluster_gap_table
    - lens_fingerprint_spec
    - cluster_fingerprint_spec
    - notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Phrase metadata (`records.parquet`), cluster assignments and
      labels (`codebook.parquet`), and headline framing lenses with constrained
      PPCA soft weights (`lenses.yml`). **Save** writes
      `_data/corpus/ai_fingerprint.yml`.

      **Assess.** Baseline variants (`{{ baselines }}`) characterise
      sensitivity of the AI vs non-AI gap to corpus weighting.

      **Address.** Write-up question 2 (§5.2): what is distinctive about public
      views of `{{ ai_label }}` relative to earlier emerging technologies?

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/07_fingerprint/parameters.yml{% endif %}`

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.size_human }}{% else %}absent — run 02_embed{% endif %}`

      **Data** `codebook.parquet + lenses.yml`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes _data/corpus/ai_fingerprint.yml{% endif %}`

  - watch:
      - concern_fingerprint
      - concern_lens_gap_table
      - benefit_lens_gap_table
    liquid: |
      ## Framing-lens prominence gaps (AI minus non-AI, pp)

      {% if concern_lens_gap_table and concern_lens_gap_table.size > 0 %}
      **Comparison:** `{{ concern_fingerprint.ai_label }}` ({{ concern_fingerprint.n_ai_reports }} reports) vs non-AI ({{ concern_fingerprint.n_non_ai_reports }} reports).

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

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: compute_fingerprint
    args:
      description: Compute AI fingerprint
      target: lens_fingerprint_spec
      compute:
        - function: compute_ai_fingerprint
          field:
            - concern_fingerprint
            - benefit_fingerprint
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
        - function: ai_fingerprint_views
          field:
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

  - type: ReloadButton
    field: reload_fingerprint
    args:
      description: Reload fingerprint
  - type: SaveButton

  - type: Section
    title: AI fingerprint parameters
    entries:
      - type: Text
        field: baselines
        args:
          description: Baselines (comma-separated)
      - type: Text
        field: ai_label
        args:
          description: Target technology label
      - type: Textarea
        field: notes
        args:
          description: Fingerprint notes
---

# AI fingerprint

Address question 2 from the write-up.
