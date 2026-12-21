---
layout: referia
permalink: /06_distance/
# =============================================================================
# Dialogue analyser — 06 report EMD / Classical MDS / PERMANOVA / PERMDISP
# =============================================================================
#
# Interactive stage executing write-up §5.2 report-space geometry:
#   1. Report-level distributions over the 75 concern and 75 benefit clusters.
#   2. Pairwise Earth Mover's Distance (EMD) using cosine distance between
#      L2-normalised cluster centroids as ground cost.
#   3. Classical (Torgerson–Gower) MDS projection into 2D report space.
#   4. PERMANOVA (9,999 permutations) and PERMDISP dispersion tests across
#      technology categories and AI vs Non-AI.
#
# Stores:
#   parameters  _data/06_distance/parameters.yml
#   input       _data/corpus/records.parquet         (written by 02_embed)
#   data        _data/corpus/codebook.parquet        (written by 03_cluster)
#   output      _data/corpus/document_distance.yml   (written by Save on 06_distance)
# =============================================================================

referia_config_version: 2
title: "Report EMD / MDS / PERMANOVA"
description: >
  Report-level distributions over clusters; pairwise EMD with cosine ground
  cost on cluster centroids; Classical MDS; PERMANOVA and PERMDISP across
  technology categories.
date: 2026-12-21
seq: 60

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
  directory: _data/06_distance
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
    - concern_centroids
    - benefit_centroids

output:
  type: yaml
  filename: document_distance.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - doc_roster
    - concern_doc_counts
    - benefit_doc_counts
    - concern_emd_matrix
    - benefit_emd_matrix
    - concern_distance
    - benefit_distance
    - distance_parameters_used
    - distance_permanova_table
    - distance_tech_table
    - concern_mds_spec
    - benefit_mds_spec
    - emd_regime_spec
    - notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Phrase-level `doc_ids`, `technologies`, `years`, and `kinds`
      from `02_embed` (`_data/corpus/records.parquet`) joined with `cluster_ids`
      and L2-normalised cluster centroids (`concern_centroids`,
      `benefit_centroids`) from `03_cluster` (`_data/corpus/codebook.parquet`).
      **Save** writes `_data/corpus/document_distance.yml`.

      **Assess.** Pairwise report EMD, Classical MDS coordinates, and
      within-technology multivariate dispersion (PERMDISP) characterise the
      geometry of report space.

      **Address.** PERMANOVA (`{{ permanova_permutations }}` permutations) tests
      how strongly report-level thematic composition is structured by technology
      domain, while `document_distance.yml` supplies the report distance
      matrices and per-report histograms used by `07_fingerprint`,
      `08_temporal`, and `11_corpus_sensitivity`.

  - liquid: |
      ## Paper reconstruction

      Each dialogue report is represented as a probability distribution over
      the 75 concern clusters (and separately over the 75 benefit clusters).
      Pairwise Earth Mover's Distance measures the minimum transport cost
      between two report profiles under `{{ ground_metric }}` distance between
      cluster centroids. Classical MDS projects the pairwise distance matrix
      into `{{ mds_components }}` dimensions; PERMANOVA evaluates the
      proportion of variance ($R^2$) associated with technology groups across
      `{{ permanova_permutations }}` label permutations, paired with PERMDISP
      to verify whether group separation reflects location shift rather than
      heterogeneous within-group spread.

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/06_distance/parameters.yml{% endif %}`

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.size_human }}{% else %}absent — run 02_embed{% endif %}`

      **Codebook** `{% if store_status.data.exists %}{{ store_status.data.path }} · {{ store_status.data.size_human }}{% else %}absent — run 03_cluster and Save{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes _data/corpus/document_distance.yml{% endif %}`

  - watch:
      - cluster_ids
      - concern_centroids
      - benefit_centroids
      - distance_permanova_table
    liquid: |
      ## PERMANOVA & PERMDISP summary

      {% unless cluster_ids and concern_centroids and benefit_centroids %}
      _Prerequisite missing in `_data/corpus/codebook.parquet`: `cluster_ids`, `concern_centroids`, or `benefit_centroids` have not been saved yet. Run **Fit k-means by kind** and **Save** on `/03_cluster/`, then click **Reload** here._
      {% endunless %}

      {% if distance_permanova_table and distance_permanova_table.size > 0 %}
      | Kind | Grouping | Reports | Groups | PERMANOVA *R*² | Pseudo-*F* | PERMANOVA *p* | PERMDISP *F* | PERMDISP *p* |
      |---|---|---|---|---|---|---|---|---|
      {% for r in distance_permanova_table %}| **{{ r.kind }}** | {{ r.grouping }} | {{ r.n }} | {{ r.n_groups }} | {{ r.r2_pct }}% | {{ r.pseudo_f }} | {{ r.permanova_p }} | {{ r.permdisp_f }} | {{ r.permdisp_p }} |
      {% endfor %}
      {% elsif cluster_ids and concern_centroids and benefit_centroids %}
      _Inputs loaded (`{{ cluster_ids | size }}` phrase assignments, `{{ concern_centroids | size }}` concern centroids, `{{ benefit_centroids | size }}` benefit centroids). Click **Compute EMD / MDS / PERMANOVA** on the right (~7 s), then **Save**._
      {% endif %}

  - type: PlotlyFigure
    field: concern_mds_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 4/3

  - type: PlotlyFigure
    field: benefit_mds_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 4/3

  - type: PlotlyFigure
    field: emd_regime_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/7

  - watch:
      - distance_tech_table
    liquid: |
      {% if distance_tech_table and distance_tech_table.size > 0 %}
      ## Technology dispersion & mean pairwise EMD

      | Technology | Reports | Concern within-tech EMD | Concern PCoA dispersion | Concern EMD to AI | Benefit within-tech EMD | Benefit PCoA dispersion | Benefit EMD to AI |
      |---|---|---|---|---|---|---|---|
      {% for t in distance_tech_table %}| **{{ t.technology }}** | {{ t.n_reports }} | {{ t.concern_within_emd }} | {{ t.concern_dispersion }} | {{ t.concern_to_ai_emd }} | {{ t.benefit_within_emd }} | {{ t.benefit_dispersion }} | {{ t.benefit_to_ai_emd }} |
      {% endfor %}
      {% endif %}

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: compute_distance
    args:
      description: Compute EMD / MDS / PERMANOVA
      target: concern_mds_spec
      compute:
        - function: compute_document_emd
          field:
            - doc_roster
            - concern_doc_counts
            - benefit_doc_counts
            - concern_emd_matrix
            - benefit_emd_matrix
            - concern_distance
            - benefit_distance
            - distance_parameters_used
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
            ground_metric: ground_metric
            permanova_permutations: permanova_permutations
            run_permdisp: run_permdisp
            mds_components: mds_components
        - function: document_distance_views
          field:
            - distance_permanova_table
            - distance_tech_table
            - concern_mds_spec
            - benefit_mds_spec
            - emd_regime_spec
          refresh: true
          row_args:
            doc_roster: doc_roster
            concern_emd_matrix: concern_emd_matrix
            benefit_emd_matrix: benefit_emd_matrix
            concern_distance: concern_distance
            benefit_distance: benefit_distance

  - type: ReloadButton
    field: reload_distance
    args:
      description: Reload distance
  - type: SaveButton

  - type: Section
    title: Document distance parameters
    entries:
      - type: Text
        field: ground_metric
        args:
          description: Centroid ground-cost metric (cosine or euclidean)
      - type: BoundedIntText
        field: permanova_permutations
        args:
          description: Label permutations for PERMANOVA and PERMDISP
          min: 99
          max: 99999
      - type: Checkbox
        field: run_permdisp
        args:
          description: Run PERMDISP within-technology dispersion test
      - type: BoundedIntText
        field: mds_components
        args:
          description: Classical MDS dimensions
          min: 2
          max: 10
      - type: Textarea
        field: notes
        args:
          description: Distance notes
---

# Report EMD / MDS / PERMANOVA

Measures semantic Earth Mover's Distance between dialogue reports using cosine
distance on L2-normalised cluster centroids, projects report space via
Classical MDS, and evaluates technology grouping via PERMANOVA and PERMDISP
(write-up §5.2).
