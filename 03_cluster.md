---
layout: referia
permalink: /03_cluster/
# =============================================================================
# Dialogue analyser — 03 k-means themes + labels
# =============================================================================
#
# Write-up: k-means k=75, seed 42, 10 initialisations; separate concern and
# benefit spaces; LLM labels from eight nearest phrases to each centroid
# (no technology names shared with the model).
# =============================================================================

referia_config_version: 2
title: "K-means themes & cluster labels"
description: >
  Address clustering. Per-kind k-means on L2-normalised embeddings (k=75
  default) and LLM cluster labels from the eight nearest phrases per centroid.
date: 2026-12-20
seq: 30

inherit:
  directory: .
  filename: 02_embed.md
  along: output
  ignore:
    - viewer
    - cache
    - compute
    - filters
    - sort
    - display

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/03_cluster
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

output:
  type: parquet
  filename: codebook.parquet
  directory: _data/corpus
  index: Name
  select: corpus
  strict_columns: false
  columns:
    - cluster_ids
    - global_cluster_ids
    - kinds
    - phrase_ids
    - unit_ids
    - doc_ids
    - technologies
    - technologies_data_split
    - years
    - concern_centroids
    - benefit_centroids
    - concern_exemplars
    - benefit_exemplars
    - concern_sizes
    - benefit_sizes
    - concern_labels
    - benefit_labels
    - codebook_embeddings
    - codebook_phrases
    - vq_mass
    - vq_inertia
    - vq_n_phrases
    - notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop: Access the exploded phrase embeddings, Assess coverage of
      the codebook, Address the write-up's theme cells.

      **Access.** Data: `_data/corpus/phrases.parquet` inherited along output
      from `02_embed`. **Save** writes singleton `_data/corpus/codebook.parquet`
      (`select: corpus`) for `04_grain` through `11_corpus_sensitivity`.

      **Assess.** Cell mass and nearest-phrase exemplars characterise how
      concern and benefit embedding spaces are covered.

      **Address.** Per-kind k-means (`n_vq: 75`, seed 42, 10 initialisations)
      followed by LLM cluster labelling (`llm_label_clusters`) from the eight
      nearest phrases per centroid. Framing lenses run on `04_grain`.

  - liquid: |
      ## Paper reconstruction

      > K-means groups embeddings into 75 clusters (random seed 42; 10
      > initialisations) … An LLM generates a label for each cluster from
      > the eight phrases closest to the cluster centre, without sharing
      > technology names with the model.

      Concern and benefit phrases are clustered and labelled separately so
      `04_grain` can group each kind's 75 cluster labels into framing lenses.

  - watch:
      - store_status
    liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/03_cluster/parameters.yml{% endif %}`

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.size_human }} · {{ store_status.input.n_rows }} phrases{% else %}absent — run 02_embed Save{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save writes codebook.parquet{% endif %}`

  - watch:
      - concern_labels
      - benefit_labels
      - concern_exemplars
      - benefit_exemplars
      - concern_sizes
      - benefit_sizes
      - codebook_phrases
      - vq_mass
      - vq_n_phrases
      - vq_inertia
    liquid: |
      ## Per-kind clusters & labels

      {% if concern_exemplars %}
      ### Concerns ({{ concern_exemplars | size }} clusters)
      {% for ex in concern_exemplars %}
      - **C{{ forloop.index0 }}** ({{ concern_sizes[forloop.index0] }} phrases){% if concern_labels and concern_labels[forloop.index0] %} — **{{ concern_labels[forloop.index0].label }}**: {{ concern_labels[forloop.index0].description }}{% else %} — _{{ ex[0] }}_{% endif %}
      {% endfor %}

      ### Benefits ({{ benefit_exemplars | size }} clusters)
      {% for ex in benefit_exemplars %}
      - **B{{ forloop.index0 }}** ({{ benefit_sizes[forloop.index0] }} phrases){% if benefit_labels and benefit_labels[forloop.index0] %} — **{{ benefit_labels[forloop.index0].label }}**: {{ benefit_labels[forloop.index0].description }}{% else %} — _{{ ex[0] }}_{% endif %}
      {% endfor %}
      {% elsif codebook_phrases %}
      _Per-kind clusters not yet fitted (legacy joint VQ codebook shown below: {{ codebook_phrases | size }} cells from {{ vq_n_phrases }} phrases · inertia {{ vq_inertia | round: 2 }}). Click **Fit k-means by kind**, then **Label clusters (LLM)**, then **Save** so `04_grain` has per-kind centroids and labels._

      {% for phrase in codebook_phrases %}
      - **C{{ forloop.index0 }}** ({{ vq_mass[forloop.index0] | round: 0 }} phrases) — {{ phrase }}
      {% endfor %}
      {% else %}
      _No clusters fitted yet. Click **Fit k-means by kind** on the right (configured k = {{ n_vq }}), then **Label clusters (LLM)**, then **Save** to write `_data/corpus/codebook.parquet`._
      {% endif %}

  - type: PlotlyFigure
    field: vq_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 4/3

execute:
  - fit_kmeans_by_kind
  - label_clusters_llm

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true
      # CIP-0009: the projection walk is derived on view from the per-kind
      # cells (global ids keep concern and benefit cells disjoint). It is not
      # saved; an unfitted store gives a blank figure.
      - function: vq_walk_figure
        field:
          - vq_spec
        refresh: true
        column_args:
          embeddings: embedding
          phrases: phrase
        row_args:
          cluster_ids: global_cluster_ids
          seed: seed
          vq_walk_speed: vq_walk_speed
          vq_walk_frames: vq_walk_frames
          vq_walk_subspace: vq_walk_subspace
          vq_walk_linger: vq_walk_linger

  - type: PopulateButton
    field: fit_kmeans_by_kind
    args:
      grain: corpus
      description: Fit k-means by kind (concern & benefit)
      target: concern_exemplars
      compute:
        function: kmeans_by_kind
        field:
          - cluster_ids
          - global_cluster_ids
          - kinds
          - phrase_ids
          - unit_ids
          - doc_ids
          - technologies
          - technologies_data_split
          - years
          - concern_centroids
          - benefit_centroids
          - concern_exemplars
          - benefit_exemplars
          - concern_sizes
          - benefit_sizes
        refresh: true
        column_args:
          embeddings: embedding
          phrases: phrase
          kinds: kind
          phrase_ids: phrase_id
          unit_ids: unit_id
          doc_ids: doc_id
          technologies: technology
          technologies_data_split: technology_data_split
          years: year
        row_args:
          n_clusters: n_vq
          seed: seed
          n_init: kmeans_n_init
          n_nearest: label_n_nearest

  - type: PopulateButton
    field: label_clusters_llm
    args:
      grain: corpus
      description: Label clusters (LLM)
      target: concern_labels
      compute:
        function: llm_label_clusters
        field:
          - concern_labels
          - benefit_labels
        refresh: true
        row_args:
          concern_exemplars: concern_exemplars
          benefit_exemplars: benefit_exemplars
          model: label_model
          temperature: label_temperature

  - type: PopulateButton
    field: fit_clusters
    args:
      description: Fit joint VQ codebook (for 06_distance)
      target: codebook_phrases
      compute:
        function: subject_vq_fit
        field:
          - codebook_embeddings
          - codebook_phrases
          - vq_mass
          - vq_inertia
          - vq_n_phrases
        refresh: true
        column_args:
          embeddings: embedding
          phrases: phrase
        row_args:
          n_vq: n_vq
          seed: seed
          kmeans_init: kmeans_init
          kmeans_n_init: kmeans_n_init
          kmeans_max_iter: kmeans_max_iter
        args:
          force_refit: true

  # CIP-0009: redraw the walk straight after a fit. The precompute above only
  # runs when the page loads or reloads; this button covers the unsaved case.
  - type: PopulateButton
    field: draw_vq_walk
    args:
      description: Draw projection walk
      target: vq_spec
      compute:
        function: vq_walk_figure
        field:
          - vq_spec
        refresh: true
        column_args:
          embeddings: embedding
          phrases: phrase
        row_args:
          cluster_ids: global_cluster_ids
          seed: seed
          vq_walk_speed: vq_walk_speed
          vq_walk_frames: vq_walk_frames
          vq_walk_subspace: vq_walk_subspace
          vq_walk_linger: vq_walk_linger

  - type: ReloadButton
    field: reload_cluster
    args:
      description: Reload cluster
  - type: SaveButton

  - type: Section
    title: Clustering & labelling parameters
    entries:
      - type: BoundedIntText
        field: n_vq
        args:
          description: k per kind (clamped to n phrases)
          min: 2
          max: 200
      - type: BoundedIntText
        field: seed
        args:
          description: Random seed
          min: 0
          max: 99999
      - type: BoundedIntText
        field: kmeans_n_init
        args:
          description: K-means initialisations
          min: 1
          max: 50
      - type: BoundedIntText
        field: label_n_nearest
        args:
          description: Nearest phrases per centroid for LLM label
          min: 1
          max: 25
      - type: Text
        field: label_model
        args:
          description: LLM model for cluster labels
      - type: BoundedFloatText
        field: label_temperature
        args:
          description: LLM temperature for cluster labels
          min: 0.0
          max: 2.0
          step: 0.1
      - type: Textarea
        field: notes
        args:
          description: Cluster notes

# CIP-0030 checks. on_fail: stop because 04_grain groups lenses with an LLM.
checks:
  - name: clustered phrases
    store: _data/corpus/codebook.parquet
    measure: value
    column: vq_n_phrases
    expect: 27199
    tolerance: 0.2
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Identifying topics and themes (19,384 concern + 7,815 benefit phrases, each in one cluster)"

  - name: concern clusters
    store: _data/corpus/codebook.parquet
    measure: items
    column: concern_labels
    expect: 75
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Identifying topics and themes (k=75 clusters for concerns)"

  - name: benefit clusters
    store: _data/corpus/codebook.parquet
    measure: items
    column: benefit_labels
    expect: 75
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Identifying topics and themes (k=75 clusters for benefits)"

---

# K-means themes & cluster labels

Separate concern and benefit codebooks at the chosen k. Labels are LLM-
generated from nearest phrases (write-up).
