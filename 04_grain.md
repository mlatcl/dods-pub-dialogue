---
layout: referia
permalink: /04_grain/
# =============================================================================
# Dialogue analyser — 04 framing lenses & PPCA soft membership
# =============================================================================
#
# Interactive stage executing the write-up's cluster → framing-lens step:
#   1. Group clusters into lenses (LLM): 5 free groupings into 8–12 lenses
#      plus the Table 5 headline grouping, with coverage repair.
#   2. Fit PPCA soft weights & σ² curve: closed-form PPCA per lens on member
#      centroids, σ² selected on the run-to-run EMD stability curve across
#      four softness rules (constrained, harder, softer, hard).
#
# Stores:
#   parameters  _data/04_grain/parameters.yml
#   input       _data/corpus/codebook.parquet   (written by 03_cluster)
#   output      _data/corpus/lenses.yml         (written by Save on 04_grain)
# =============================================================================

referia_config_version: 2
title: "Grain: framing lenses and PPCA soft membership"
description: >
  Group the 75 concern and 75 benefit cluster labels into framing lenses via
  LLM, evaluate five-run co-membership stability, and fit per-lens PPCA soft
  weights across the four σ² rules.
date: 2026-12-20
seq: 40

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
  directory: _data/04_grain
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: parquet
  filename: codebook.parquet
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - concern_centroids
    - benefit_centroids
    - concern_exemplars
    - benefit_exemplars
    - concern_sizes
    - benefit_sizes
    - concern_labels
    - benefit_labels

output:
  type: yaml
  filename: lenses.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - concern_lens_runs
    - benefit_lens_runs
    - concern_lens_headline
    - benefit_lens_headline
    - lens_stability
    - sigma2_curve
    - sigma2_selected
    - concern_lens_names
    - benefit_lens_names
    - concern_soft_weights
    - benefit_soft_weights
    - soft_weight_arms
    - concern_lens_table
    - benefit_lens_table
    - concern_sigma2_table
    - benefit_sigma2_table
    - concern_sigma2_spec
    - benefit_sigma2_spec
    - notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Per-kind cluster centroids, sizes, and LLM cluster labels
      from `03_cluster` (`_data/corpus/codebook.parquet`). **Save** writes
      `_data/corpus/lenses.yml`.

      **Assess.** Co-membership agreement (Jaccard over cluster pairs) across
      `{{ n_lens_runs }}` free LLM runs and effective support along the σ² grid
      measure grouping stability.

      **Address.** Framing lenses for concerns and benefits (`llm_group_lenses`)
      and PPCA soft cluster→lens weights (`ppca_lens_soft_weights`) across the
      four multiverse softness rules (`constrained`, `harder`, `softer`, `hard`).

  - liquid: |
      ## Paper reconstruction

      An LLM groups the 75 cluster labels of each kind into 8–12 framing
      lenses, with a repair pass so every cluster has a lens. Five free runs
      measure stability as co-membership agreement (Jaccard over cluster
      pairs). The headline grouping follows write-up Table 5: 10 concern and
      11 benefit lenses.

      Each lens gets a closed-form PPCA fit on its member-cluster centroids;
      a cluster's soft weight over lenses is the normalised PPCA likelihood
      at a shared σ² selected from the run-to-run EMD stability curve within
      the 0.2–0.6 × lens-count effective-support band.

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/04_grain/parameters.yml{% endif %}`

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.size_human }}{% else %}absent — run 03_cluster and Save{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes _data/corpus/lenses.yml{% endif %}`

  - watch:
      - concern_labels
      - benefit_labels
      - concern_lens_table
      - benefit_lens_table
      - lens_stability
      - concern_sigma2_table
      - benefit_sigma2_table
    liquid: |
      ## Framing lenses & stability

      {% unless concern_labels and benefit_labels %}
      _Prerequisite missing in `_data/corpus/codebook.parquet`: per-kind cluster centroids and LLM cluster labels (`concern_labels`, `benefit_labels`) have not been saved yet. On `/03_cluster/`, run **Fit k-means by kind**, **Label clusters (LLM)**, and **Save**, then click **Reload** here._
      {% endunless %}

      {% if concern_lens_table %}
      ### Concern lenses ({{ concern_lens_table | size }} headline lenses{% if lens_stability.concern %} · mean Jaccard {{ lens_stability.concern.mean_jaccard | round: 3 }} over {{ lens_stability.concern.n_lenses | size }} free runs [{{ lens_stability.concern.n_lenses | join: ", " }}]{% endif %})

      | Lens | Clusters | Phrases | Strongest soft members (constrained σ²) |
      |---|---|---|---|
      {% for l in concern_lens_table %}| **{{ l.lens }}** | {{ l.n_clusters }} | {{ l.n_phrases }} | {{ l.soft_top | default: "—" }} |
      {% endfor %}

      {% if concern_sigma2_table and concern_sigma2_table.size > 0 %}
      | Rule | σ² | Effective support |
      |---|---|---|
      {% for r in concern_sigma2_table %}| {{ r.rule }} | {{ r.sigma2_label }} | {{ r.eff_support | round: 2 }} |
      {% endfor %}
      {% endif %}

      ### Benefit lenses ({{ benefit_lens_table | size }} headline lenses{% if lens_stability.benefit %} · mean Jaccard {{ lens_stability.benefit.mean_jaccard | round: 3 }} over {{ lens_stability.benefit.n_lenses | size }} free runs [{{ lens_stability.benefit.n_lenses | join: ", " }}]{% endif %})

      | Lens | Clusters | Phrases | Strongest soft members (constrained σ²) |
      |---|---|---|---|
      {% for l in benefit_lens_table %}| **{{ l.lens }}** | {{ l.n_clusters }} | {{ l.n_phrases }} | {{ l.soft_top | default: "—" }} |
      {% endfor %}

      {% if benefit_sigma2_table and benefit_sigma2_table.size > 0 %}
      | Rule | σ² | Effective support |
      |---|---|---|
      {% for r in benefit_sigma2_table %}| {{ r.rule }} | {{ r.sigma2_label }} | {{ r.eff_support | round: 2 }} |
      {% endfor %}
      {% endif %}
      {% elsif concern_labels and benefit_labels %}
      _Clusters and labels loaded ({{ concern_labels | size }} concern clusters, {{ benefit_labels | size }} benefit clusters). Click **Group clusters into lenses (LLM)** on the right, then **Fit PPCA soft weights & σ² curve**, then **Save**._
      {% endif %}

  - type: PlotlyFigure
    field: concern_sigma2_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 4/3

  - type: PlotlyFigure
    field: benefit_sigma2_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 4/3

  - watch:
      - concern_lens_table
      - benefit_lens_table
    liquid: |
      {% if concern_lens_table %}
      ## Lens membership

      ### Concerns
      {% for l in concern_lens_table %}**{{ l.lens }}** — {{ l.members }}

      {% endfor %}

      ### Benefits
      {% for l in benefit_lens_table %}**{{ l.lens }}** — {{ l.members }}

      {% endfor %}
      {% endif %}

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: group_lenses_llm
    args:
      description: Group clusters into lenses (LLM)
      target: concern_lens_table
      compute:
        - function: llm_group_lenses
          field:
            - concern_lens_runs
            - benefit_lens_runs
            - concern_lens_headline
            - benefit_lens_headline
            - lens_stability
          refresh: true
          row_args:
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            concern_centroids: concern_centroids
            benefit_centroids: benefit_centroids
            n_lens_runs: n_lens_runs
            lens_min: lens_min
            lens_max: lens_max
            concern_lenses: concern_lenses
            benefit_lenses: benefit_lenses
            model: lens_model
            temperature: lens_temperature
        - function: lens_grain_views
          field:
            - concern_lens_table
            - benefit_lens_table
            - concern_sigma2_table
            - benefit_sigma2_table
            - concern_sigma2_spec
            - benefit_sigma2_spec
          refresh: true
          row_args:
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            concern_sizes: concern_sizes
            benefit_sizes: benefit_sizes
            concern_lens_headline: concern_lens_headline
            benefit_lens_headline: benefit_lens_headline
            lens_stability: lens_stability
            sigma2_curve: sigma2_curve
            sigma2_selected: sigma2_selected
            concern_soft_weights: concern_soft_weights
            benefit_soft_weights: benefit_soft_weights

  - type: PopulateButton
    field: fit_ppca_soft_weights
    args:
      description: Fit PPCA soft weights & σ² curve
      target: concern_sigma2_spec
      compute:
        - function: ppca_lens_soft_weights
          field:
            - sigma2_curve
            - sigma2_selected
            - concern_lens_names
            - benefit_lens_names
            - concern_soft_weights
            - benefit_soft_weights
            - soft_weight_arms
          refresh: true
          row_args:
            concern_centroids: concern_centroids
            benefit_centroids: benefit_centroids
            concern_lens_runs: concern_lens_runs
            benefit_lens_runs: benefit_lens_runs
            concern_lens_headline: concern_lens_headline
            benefit_lens_headline: benefit_lens_headline
            sigma2_rules: sigma2_rules
            sigma2_log_min: sigma2_log_min
            sigma2_log_max: sigma2_log_max
            sigma2_steps: sigma2_steps
            support_low: support_low
            support_high: support_high
        - function: lens_grain_views
          field:
            - concern_lens_table
            - benefit_lens_table
            - concern_sigma2_table
            - benefit_sigma2_table
            - concern_sigma2_spec
            - benefit_sigma2_spec
          refresh: true
          row_args:
            concern_labels: concern_labels
            benefit_labels: benefit_labels
            concern_sizes: concern_sizes
            benefit_sizes: benefit_sizes
            concern_lens_headline: concern_lens_headline
            benefit_lens_headline: benefit_lens_headline
            lens_stability: lens_stability
            sigma2_curve: sigma2_curve
            sigma2_selected: sigma2_selected
            concern_soft_weights: concern_soft_weights
            benefit_soft_weights: benefit_soft_weights

  - type: ReloadButton
    field: reload_grain
    args:
      description: Reload lenses
  - type: SaveButton

  - type: Section
    title: Lens & PPCA parameters
    entries:
      - type: Text
        field: lens_model
        args:
          description: LLM model for lens grouping
      - type: BoundedFloatText
        field: lens_temperature
        args:
          description: Sampling temperature for free runs
          min: 0.0
          max: 2.0
          step: 0.1
      - type: BoundedIntText
        field: n_lens_runs
        args:
          description: Number of free LLM lens runs
          min: 2
          max: 20
      - type: BoundedIntText
        field: lens_min
        args:
          description: Minimum lenses per free run
          min: 2
          max: 25
      - type: BoundedIntText
        field: lens_max
        args:
          description: Maximum lenses per free run
          min: 2
          max: 30
      - type: Textarea
        field: concern_lenses
        args:
          description: Headline concern lenses (; separated)
          rows: 3
      - type: Textarea
        field: benefit_lenses
        args:
          description: Headline benefit lenses (; separated)
          rows: 3
      - type: BoundedFloatText
        field: sigma2_log_min
        args:
          description: log10(σ²) grid minimum
          min: -8.0
          max: 2.0
          step: 0.5
      - type: BoundedFloatText
        field: sigma2_log_max
        args:
          description: log10(σ²) grid maximum
          min: -4.0
          max: 4.0
          step: 0.5
      - type: BoundedIntText
        field: sigma2_steps
        args:
          description: σ² grid steps
          min: 5
          max: 100
      - type: BoundedFloatText
        field: support_low
        args:
          description: Effective-support band lower fraction
          min: 0.05
          max: 0.95
          step: 0.05
      - type: BoundedFloatText
        field: support_high
        args:
          description: Effective-support band upper fraction
          min: 0.05
          max: 0.95
          step: 0.05
      - type: Textarea
        field: notes
        args:
          description: Notes on these lenses
---

# Grain: framing lenses and PPCA soft membership

Groups clusters into the write-up's framing lenses and records how firmly
each cluster belongs to each lens under the four σ² rules.
