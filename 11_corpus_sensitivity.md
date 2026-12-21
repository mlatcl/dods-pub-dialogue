---
layout: referia
permalink: /11_corpus_sensitivity/
# =============================================================================
# Dialogue analyser — 11 corpus & metadata sensitivity
# =============================================================================
#
# Re-evaluates the report-space (06) and shared-structure (05) headlines on
# corpus variants from the write-up Robustness section:
#   1. Phrase floors: keep reports with >= 20 / 50 / 100 phrases of the kind.
#   2. Presence at 25% / 50% / 75% of the cross-technology mean prominence.
#   3. Drop technologies with fewer than three reports.
#   4. Alternative technology coding (`technology_data_split`).
# Technology labels are read from corpus_metadata.yml at compute time, so a
# relabelled report needs no re-extraction.
#
# Stores:
#   parameters  _data/11_corpus_sensitivity/parameters.yml
#   input       _data/corpus/records.parquet          (written by 02_embed)
#   data        _data/corpus/codebook.parquet         (written by 03_cluster)
#   metadata    _data/corpus/corpus_metadata.yml      (written by 00_fetch)
#   output      _data/corpus/corpus_sensitivity.yml   (written by Save on 11)
# =============================================================================

referia_config_version: 2
title: "Corpus & metadata sensitivity"
description: >
  Phrase-count floors per report; relative-prominence thresholds; drop
  thinly represented technologies; alternative technology coding.
date: 2026-12-21
seq: 110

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
  directory: _data/11_corpus_sensitivity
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
  filename: corpus_sensitivity.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - corpus_sensitivity_table
    - corpus_sensitivity_parameters_used
    - notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Phrase-level `doc_ids` and `kinds` (`records.parquet`),
      cluster assignments and centroids (`codebook.parquet`), and technology
      labels from `corpus_metadata.yml`.

      **Assess.** Not applicable: every check varies an Address choice.

      **Address.** Report EMD is computed once per kind; each check subsets
      reports or relabels them and recomputes PERMANOVA (technology and AI vs
      non-AI), mean EMD within AI and between AI and non-AI reports, the
      number of cross-cutting clusters, median coverage and its permutation
      p-value.

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 02_embed{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Run corpus / metadata sensitivity, then Save{% endif %}`

  - liquid: |
      {% if corpus_sensitivity_table %}
      ## Sensitivity checks

      | Check | Kind | Reports | Techs | AI | Tech R² (p) | AI R² (p) | EMD within AI | EMD AI↔non-AI | Cross-cutting | Median cov. (p) |
      | --- | --- | ---: | ---: | ---: | --- | --- | ---: | ---: | ---: | --- |
      {% for r in corpus_sensitivity_table %}| {{ r.check_id }} | {{ r.kind }} | {{ r.n_reports }} | {{ r.n_technologies }} | {{ r.n_ai_reports }} | {{ r.permanova_tech_r2 | round: 3 }} ({{ r.permanova_tech_p | round: 4 }}) | {{ r.permanova_ai_r2 | round: 3 }} ({{ r.permanova_ai_p | round: 4 }}) | {{ r.within_ai_emd | round: 3 }} | {{ r.between_ai_non_ai_emd | round: 3 }} | {{ r.n_cross_cutting }} | {{ r.median_coverage | round: 3 }} ({{ r.coverage_p | round: 3 }}) |
      {% endfor %}
      {% endif %}

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: compute_corpus_sensitivity
    args:
      description: Run corpus / metadata sensitivity
      target: corpus_sensitivity_table
      compute:
        function: run_corpus_sensitivity
        field:
          - corpus_sensitivity_table
          - corpus_sensitivity_parameters_used
        refresh: true
        args:
          metadata_path: _data/corpus/corpus_metadata.yml
          seed: 0
        row_args:
          doc_ids: doc_ids
          kinds: kinds
          cluster_ids: cluster_ids
          concern_centroids: concern_centroids
          benefit_centroids: benefit_centroids
          technology_field: technology_field
          data_split_technology_field: data_split_technology_field
          min_phrases_per_report: min_phrases_per_report
          relative_prominence_fractions: relative_prominence_fractions
          min_reports_per_tech: min_reports_per_tech
          crosscut_tech_fraction: crosscut_tech_fraction
          ground_metric: ground_metric
          n_permutations: n_permutations
  - type: ReloadButton
    field: reload_corpus_sensitivity
    args:
      description: Reload corpus sensitivity
  - type: SaveButton

  - type: Section
    title: Corpus-sensitivity parameters
    entries:
      - type: Text
        field: min_phrases_per_report
        args:
          description: Phrase floors per report (comma-separated)
      - type: Text
        field: relative_prominence_fractions
        args:
          description: Prominence fractions of the cross-technology mean
      - type: BoundedIntText
        field: min_reports_per_tech
        args:
          description: Minimum reports per technology
          min: 1
          max: 20
      - type: Text
        field: technology_field
        args:
          description: Primary technology field in corpus_metadata.yml
      - type: Text
        field: data_split_technology_field
        args:
          description: Alternative technology field in corpus_metadata.yml
      - type: BoundedIntText
        field: n_permutations
        args:
          description: Permutations per test
          min: 0
          max: 99999

  - type: Section
    title: Corpus-sensitivity notes
    entries:
      - type: Textarea
        field: notes
        args:
          description: Corpus-sensitivity notes
---

# Corpus & metadata sensitivity

Robustness checks from the write-up Robustness section.
