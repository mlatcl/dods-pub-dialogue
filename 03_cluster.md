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
# UI template: dods-ai-dialogue/03_vq.md (side_by_side, Store status, Save).
# =============================================================================

referia_config_version: 2
title: "K-means themes & cluster labels"
description: >
  Address clustering. K-means on L2-normalised embeddings (k=75 default);
  label each cluster from nearest phrases.
date: 2026-12-17
seq: 30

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
  directory: _data/03_cluster
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: parquet
  filename: records.parquet
  directory: _data/corpus
  index: Name

output:
  type: parquet
  filename: codebook.parquet
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - cluster_ids
    - codebook_embeddings
    - codebook_phrases
    - vq_mass
    - vq_spec
    - vq_inertia
    - vq_n_phrases

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop: Access the packed embeddings, Assess coverage of
      the codebook, Address the write-up's theme cells.

      **Access.** Data: `_data/corpus/records.parquet` from `02_embed`.
      Fit writes `_data/corpus/codebook.parquet` and
      `cluster_assignments.parquet`.

      **Assess.** Cell mass and nearest-phrase labels characterise how
      the embedding space is covered.

      **Address.** k-means with `n_vq: 75` (seed 42) is the
      write-up's theme step. Lenses are `04_grain`.

  - liquid: |
      ## Paper reconstruction

      Independent reconstruction. Tweaks: `parameters.yml`.

      > K-means groups embeddings into 75 clusters (random seed 42; 10
      > initialisations) … An LLM generates a label for each cluster from
      > the eight phrases closest to the cluster centre, without sharing
      > technology names with the model.

      Sensitivity ks 60/90 feed the multiverse. Concern and benefit are
      clustered separately.

  - liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/03_cluster/parameters.yml{% endif %}`

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.size_human }}{% else %}absent — run 02_embed pack{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Fit k-means writes codebook.parquet{% endif %}`

      ## What this page is

      Corpus-level fit on the one packed corpus row. **Fit k-means**
      computes the codebook in memory; **Save** writes `codebook.parquet`
      and persists parameters / notes.

      Not yet reconstructed: LLM cluster labels and separate concern /
      benefit codebooks. Each cell shows its nearest exemplar phrase.

  - watch:
      - codebook_phrases
      - vq_mass
      - vq_n_phrases
      - vq_inertia
    liquid: |
      ## Codebook cells

      {% if codebook_phrases %}
      **Fitted:** {{ codebook_phrases | size }} cells from {{ vq_n_phrases }} phrases · inertia {{ vq_inertia | round: 2 }}

      {% for phrase in codebook_phrases %}
      - **C{{ forloop.index0 }}** ({{ vq_mass[forloop.index0] | round: 0 }} phrases) — {{ phrase }}
      {% endfor %}
      {% else %}
      _No codebook fitted yet. Click **Fit k-means** on the right (configured k = {{ n_vq }}), then **Save** to write `_data/corpus/codebook.parquet`._
      {% endif %}

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: PopulateButton
    field: fit_clusters
    args:
      description: Fit k-means (overwrites codebook)
      target: codebook_phrases
      compute:
        function: subject_vq_fit
        field:
          - cluster_ids
          - codebook_embeddings
          - codebook_phrases
          - vq_mass
          - vq_spec
          - vq_inertia
          - vq_n_phrases
        refresh: true
        row_args:
          embeddings: embeddings
          phrases: phrases
          n_vq: n_vq
          seed: seed
          kmeans_init: kmeans_init
          kmeans_n_init: kmeans_n_init
          kmeans_max_iter: kmeans_max_iter
          vq_walk_speed: vq_walk_speed
          vq_walk_frames: vq_walk_frames
          vq_walk_subspace: vq_walk_subspace
          vq_walk_linger: vq_walk_linger
        args:
          force_refit: true
  - type: ReloadButton
    field: reload_cluster
    args:
      description: Reload cluster
  - type: SaveButton
  - type: Section
    title: Clustering
    entries:
      - type: BoundedIntText
        field: n_vq
        args:
          description: k (clamped to n phrases)
          min: 10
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
      - type: Textarea
        field: notes
        args:
          description: Cluster notes
---

# K-means themes & cluster labels

Separate concern and benefit codebooks at the chosen k. Labels are LLM-
generated from nearest phrases (write-up).
