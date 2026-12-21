---
layout: referia
permalink: /08_temporal/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "Temporal dynamics (AI)"
description: >
  AI reports in three windows; normalised entropy; top-cluster prominence;
  PERMANOVA on report EMD for windows and ChatGPT split.
date: 2026-12-21
seq: 80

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
  directory: _data/08_temporal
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
    - years
    - kinds

data:
  type: parquet
  filename: codebook.parquet
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - cluster_ids
    - concern_labels
    - benefit_labels
    - concern_centroids
    - benefit_centroids

output:
  type: yaml
  filename: temporal.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - concern_temporal
    - benefit_temporal
    - temporal_parameters_used
    - temporal_window_table
    - temporal_permanova_table
    - concern_trajectory_table
    - benefit_trajectory_table
    - concern_temporal_spec
    - benefit_temporal_spec
    - temporal_entropy_spec
    - notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** AI dialogue reports and publication years (`records.parquet`)
      joined with cluster assignments, labels, and centroids
      (`codebook.parquet`). **Save** writes `_data/corpus/temporal.yml`.

      **Assess.** Window report counts, phrase counts, and normalised Shannon
      entropy across `{{ windows }}` characterise temporal coverage and
      thematic breadth.

      **Address.** Write-up question 3 (§5.2): how stable are public views of
      AI across publication eras and across the `{{ chatgpt_split }}` ChatGPT
      split?

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/08_temporal/parameters.yml{% endif %}`

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.size_human }}{% else %}absent — run 02_embed{% endif %}`

      **Codebook** `{% if store_status.data.exists %}{{ store_status.data.path }} · {{ store_status.data.size_human }}{% else %}absent — run 03_cluster and Save{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes _data/corpus/temporal.yml{% endif %}`

  - watch:
      - temporal_window_table
      - temporal_permanova_table
    liquid: |
      ## Window entropy & temporal EMD PERMANOVA (AI reports)

      {% if temporal_window_table and temporal_window_table.size > 0 %}
      ### Coverage & normalised Shannon entropy

      | Kind | Window | AI reports | Phrases | Represented clusters (*K_w*) | *H* / ln *K_w* | *H* / ln *K* |
      |---|---|---|---|---|---|---|
      {% for r in temporal_window_table %}| **{{ r.kind }}** | {{ r.window }} | {{ r.n_reports }} | {{ r.n_phrases }} | {{ r.k_represented }} | {{ r.entropy_kw }} | {{ r.entropy_fixed_k }} |
      {% endfor %}

      ### Temporal PERMANOVA & PERMDISP

      | Kind | Partition | AI reports | Groups | PERMANOVA *R*² | Pseudo-*F* | PERMANOVA *p* | PERMDISP *F* | PERMDISP *p* |
      |---|---|---|---|---|---|---|---|---|
      {% for r in temporal_permanova_table %}| **{{ r.kind }}** | {{ r.partition }} | {{ r.n_reports }} | {{ r.n_groups }} | {{ r.r2_pct }}% | {{ r.pseudo_f }} | {{ r.p_value }} | {{ r.permdisp_f }} | {{ r.permdisp_p }} |
      {% endfor %}
      {% elsif cluster_ids and concern_centroids and benefit_centroids %}
      _Inputs loaded (`{{ cluster_ids | size }}` phrase assignments). Click **Compute temporal analysis** on the right (~4 s), then **Save**._
      {% else %}
      _Prerequisite missing in `_data/corpus/codebook.parquet`: run **Fit k-means by kind** and **Save** on `/03_cluster/` first._
      {% endif %}

  - type: PlotlyFigure
    field: temporal_entropy_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/7

  - type: PlotlyFigure
    field: concern_temporal_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/8

  - type: PlotlyFigure
    field: benefit_temporal_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/8

  - watch:
      - concern_trajectory_table
      - benefit_trajectory_table
    liquid: |
      {% if concern_trajectory_table and concern_trajectory_table.size > 0 %}
      ## Top AI cluster trajectories across windows

      ### Concerns

      | ID | Cluster | Overall AI (%) | Window trajectory | Post − Pre ChatGPT (pp) |
      |---|---|---|---|---|
      {% for r in concern_trajectory_table %}| {{ r.cluster_id }} | **{{ r.label }}** | {{ r.overall_pct }}% | {{ r.window_track }} | {{ r.chatgpt_delta_pp }} |
      {% endfor %}

      ### Benefits

      | ID | Cluster | Overall AI (%) | Window trajectory | Post − Pre ChatGPT (pp) |
      |---|---|---|---|---|
      {% for r in benefit_trajectory_table %}| {{ r.cluster_id }} | **{{ r.label }}** | {{ r.overall_pct }}% | {{ r.window_track }} | {{ r.chatgpt_delta_pp }} |
      {% endfor %}
      {% endif %}

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: compute_temporal
    args:
      description: Compute temporal analysis
      target: temporal_entropy_spec
      compute:
        - function: compute_temporal_dynamics
          field:
            - concern_temporal
            - benefit_temporal
            - temporal_parameters_used
          refresh: true
          args:
            seed: 0
          row_args:
            doc_ids: doc_ids
            technologies: technologies
            years: years
            kinds: kinds
            cluster_ids: cluster_ids
            concern_centroids: concern_centroids
            benefit_centroids: benefit_centroids
            windows: windows
            chatgpt_split: chatgpt_split
            top_n_clusters: top_n_clusters
            permanova_permutations: permanova_permutations
        - function: temporal_dynamics_views
          field:
            - temporal_window_table
            - temporal_permanova_table
            - concern_trajectory_table
            - benefit_trajectory_table
            - concern_temporal_spec
            - benefit_temporal_spec
            - temporal_entropy_spec
          refresh: true
          row_args:
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            concern_temporal: concern_temporal
            benefit_temporal: benefit_temporal

  - type: ReloadButton
    field: reload_temporal
    args:
      description: Reload temporal
  - type: SaveButton

  - type: Section
    title: Temporal parameters
    entries:
      - type: Text
        field: windows
        args:
          description: Publication windows (comma-separated)
      - type: Text
        field: chatgpt_split
        args:
          description: Pre/post ChatGPT split
      - type: BoundedIntText
        field: top_n_clusters
        args:
          description: Top AI clusters to track
          min: 5
          max: 25
      - type: BoundedIntText
        field: permanova_permutations
        args:
          description: PERMANOVA permutations
          min: 99
          max: 99999
      - type: Textarea
        field: notes
        args:
          description: Temporal notes
---

# Temporal dynamics (AI)

Address question 3 from the write-up.
