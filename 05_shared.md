---
layout: referia
permalink: /05_shared/
# =============================================================================
# Dialogue analyser — 05 shared structure / cross-cutting themes
# =============================================================================
#
# Interactive stage executing write-up §5.1 (question 1: shared structure):
#   1. Per-technology cluster relative prominence (equal weight across T=11
#      technologies) for the 75 concern and 75 benefit clusters.
#   2. Substantive presence rule (>= 0.5 × cross-technology mean when
#      coverage_half_mean is enabled) and cross-cutting classification
#      (present in >= ceil(crosscut_tech_fraction × T) technologies).
#   3. 1,000-permutation test reassigning technology labels across reports
#      with document counts per technology held fixed.
#
# Stores:
#   inherit     04_grain.md (codebook.parquet + lenses.yml)
#   parameters  _data/05_shared/parameters.yml
#   output      _data/corpus/shared_structure.yml (written by Save on 05_shared)
# =============================================================================

referia_config_version: 2
title: "Shared structure / cross-cutting themes"
description: >
  Technology-equalised cluster prominence, cross-cutting coverage rule across
  the compared technology domains, and report-label permutation test.
date: 2026-12-21
seq: 50

inherit:
  directory: .
  filename: 04_grain.md
  ignore:
    - viewer

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/05_shared
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

output:
  type: yaml
  filename: shared_structure.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - concern_shared
    - benefit_shared
    - shared_parameters_used
    - shared_headline_table
    - tech_summary_table
    - concern_cluster_table
    - benefit_cluster_table
    - shared_coverage_spec
    - shared_permutation_spec
    - shared_notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Phrase-level `doc_ids`, `technologies`, `kinds`,
      `cluster_ids`, and LLM cluster labels from `03_cluster`
      (`_data/corpus/codebook.parquet`).
      **Save** writes `_data/corpus/shared_structure.yml`.

      **Assess.** Technology-equalised cluster prominence and report-label
      permutation nulls characterise cross-technology coverage before asking
      what is distinctive to AI (`07_fingerprint`).

      **Address.** Write-up §5.1 (question 1): whether public dialogues across
      emerging technology domains draw on a shared repertoire of
      concerns and aspirations.

  - liquid: |
      ## Paper reconstruction

      Within each technology category and kind, cluster relative prominence is
      the proportion of that technology's extracted phrases assigned to the
      cluster; cross-technology mean prominence weights all compared technologies
      equally so high-volume AI dialogues do not dominate. A cluster has
      substantive presence in a technology when its prominence is at least half
      its equal-technology mean (`coverage_half_mean`), and is classified as
      **cross-cutting** when present in at least `ceil(crosscut_tech_fraction × T)`
      technologies (five of ten at `0.5`). Reports labelled
      `{{ comparison_excluded_technologies }}` help to build the clusters but are
      left out here and in every later comparison (CIP-0005). A reference distribution from
      `{{ n_permutations }}` permutations of report technology labels (fixing
      each technology's report count) tests whether observed median coverage is
      lower than under random technology assignment. Mean coverage is reported
      beside it as a secondary measure, because the median takes few values.

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/05_shared/parameters.yml{% endif %}`

      **Upstream** `inherited from 04_grain (codebook.parquet + lenses.yml)`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes _data/corpus/shared_structure.yml{% endif %}`

  - watch:
      - cluster_ids
      - concern_labels
      - benefit_labels
      - shared_headline_table
      - shared_parameters_used
      - tech_summary_table
    liquid: |
      ## Shared-structure headline & corpus balance

      {% unless cluster_ids and concern_labels and benefit_labels %}
      _Prerequisite missing in `_data/corpus/codebook.parquet`: `cluster_ids`, `concern_labels`, or `benefit_labels` have not been saved yet. Run **Fit k-means by kind**, **Label clusters (LLM)**, and **Save** on `/03_cluster/`, then click **Reload** here._
      {% endunless %}

      {% if shared_headline_table and shared_headline_table.size > 0 %}
      {{ shared_parameters_used.n_reports }} reports in {{ shared_parameters_used.n_technologies }} domains are compared{% if shared_parameters_used.comparison_excluded_technologies.size > 0 %}; left out: {{ shared_parameters_used.comparison_excluded_technologies | join: ', ' }}{% endif %}.

      | Kind | Cross-cutting | Share | Rule | Obs. median coverage | Null mean (5–95%) | One-sided *p* | Obs. mean coverage | One-sided *p* (mean) |
      |---|---|---|---|---|---|---|---|---|
      {% for r in shared_headline_table %}| **{{ r.kind }}** | {{ r.n_cross_cutting }} / {{ r.n_clusters }} | {{ r.pct_cross_cutting }}% | {{ r.threshold_rule }} | {{ r.observed_median_coverage }} | {{ r.null_mean }} {{ r.null_interval_90 }} | {{ r.pvalue }} | {{ r.observed_mean_coverage }} | {{ r.mean_pvalue }} |
      {% endfor %}

      {% if tech_summary_table and tech_summary_table.size > 0 %}
      ### Technology volume & substantive cluster breadth

      | Technology | Reports | Concern phrases | Share | Concern clusters present | Benefit phrases | Share | Benefit clusters present |
      |---|---|---|---|---|---|---|---|
      {% for t in tech_summary_table %}| **{{ t.technology }}** | {{ t.n_reports }} | {{ t.n_concern_phrases }} | {{ t.concern_share_pct }}% | {{ t.n_concern_present }} | {{ t.n_benefit_phrases }} | {{ t.benefit_share_pct }}% | {{ t.n_benefit_present }} |
      {% endfor %}
      {% endif %}
      {% elsif cluster_ids and concern_labels and benefit_labels %}
      _Inputs loaded (`{{ cluster_ids | size }}` phrase assignments, `{{ concern_labels | size }}` concern clusters, `{{ benefit_labels | size }}` benefit clusters). Click **Compute shared structure** on the right, then **Save**._
      {% endif %}

  - type: PlotlyFigure
    field: shared_coverage_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/7

  - type: PlotlyFigure
    field: shared_permutation_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 16/7

  - watch:
      - concern_cluster_table
      - benefit_cluster_table
    liquid: |
      {% if concern_cluster_table and concern_cluster_table.size > 0 %}
      ## Cluster coverage across technologies

      ### Concern clusters ({{ concern_cluster_table | size }} clusters, ordered by technology breadth)

      | ID | Theme | Phrases | Equal-tech mean | Techs present | Status | Top technologies |
      |---|---|---|---|---|---|---|
      {% for c in concern_cluster_table %}| {{ c.cluster_id }} | **{{ c.label }}** | {{ c.n_phrases }} | {{ c.equal_tech_mean_pct }}% | {{ c.n_techs_present }} ({{ c.coverage_pct }}%) | {{ c.status }} | {{ c.top_techs }} |
      {% endfor %}

      ### Benefit clusters ({{ benefit_cluster_table | size }} clusters, ordered by technology breadth)

      | ID | Theme | Phrases | Equal-tech mean | Techs present | Status | Top technologies |
      |---|---|---|---|---|---|---|
      {% for c in benefit_cluster_table %}| {{ c.cluster_id }} | **{{ c.label }}** | {{ c.n_phrases }} | {{ c.equal_tech_mean_pct }}% | {{ c.n_techs_present }} ({{ c.coverage_pct }}%) | {{ c.status }} | {{ c.top_techs }} |
      {% endfor %}
      {% endif %}

execute:
  - compute_shared

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: compute_shared
    args:
      grain: corpus
      description: Compute shared structure
      target: shared_coverage_spec
      compute:
        - function: compute_shared_structure
          field:
            - concern_shared
            - benefit_shared
            - shared_parameters_used
          refresh: true
          args:
            seed: 0
          row_args:
            doc_ids: doc_ids
            technologies: technologies
            kinds: kinds
            cluster_ids: cluster_ids
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            coverage_half_mean: coverage_half_mean
            crosscut_tech_fraction: crosscut_tech_fraction
            n_permutations: n_permutations
            comparison_excluded_technologies: comparison_excluded_technologies
        - function: shared_structure_views
          field:
            - shared_headline_table
            - tech_summary_table
            - concern_cluster_table
            - benefit_cluster_table
            - shared_coverage_spec
            - shared_permutation_spec
          refresh: true
          row_args:
            doc_ids: doc_ids
            technologies: technologies
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            concern_sizes: concern_sizes
            benefit_sizes: benefit_sizes
            concern_shared: concern_shared
            benefit_shared: benefit_shared

  - type: ReloadButton
    field: reload_shared
    args:
      description: Reload shared structure
  - type: SaveButton

  - type: Section
    title: Shared-structure parameters
    entries:
      - type: Checkbox
        field: coverage_half_mean
        args:
          description: Substantive presence ≥ half equal-technology mean (vs any presence)
      - type: BoundedFloatText
        field: crosscut_tech_fraction
        args:
          description: Minimum fraction of technologies for cross-cutting classification
          min: 0.1
          max: 1.0
          step: 0.05
      - type: BoundedIntText
        field: n_permutations
        args:
          description: Report-label permutations for median-coverage test
          min: 100
          max: 10000
      - type: Text
        field: comparison_excluded_technologies
        args:
          description: Labels left out of every technology comparison (comma-separated)
      - type: Textarea
        field: shared_notes
        args:
          description: Notes on shared-structure results
---

# Shared structure / cross-cutting themes

Evaluates cross-technology prominence, cross-cutting coverage, and report-label
permutation nulls across the compared technology domains (write-up §5.1).
