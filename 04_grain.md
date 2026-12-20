---
layout: referia
permalink: /04_grain/
# =============================================================================
# Dialogue analyser — 04 subject grain (framing lenses)
# =============================================================================
#
# UI template: dods-ai-dialogue/04_grain.md, retargeted at this corpus.
# Compute is the vongole-admitted subject_grain_* family (CIP-0005):
# seed fit k=1, then Propose split / Confirm / Undo / Reset.
#
# Gap against the write-up: the paper groups 75 LLM cluster labels into
# 8–12 lenses over five LLM runs. No admitted compute does that
# (03_cluster has no cluster labels yet), so this page reconstructs lenses
# geometrically with MPPCA on the codebook. Table 5 names stay in
# parameters.yml as the reference mapping.
#
# Stores
#   parameters  _data/04_grain/parameters.yml  (σ², EM, n_exemplars, lens_weight)
#   input       _data/corpus/codebook.parquet  (VQ codebook from 03_cluster)
#   output      _data/corpus/scores.yml        (R, planes, labels)
# Knobs live in parameters.yml only; listing them as output columns would
# shadow them with NaN before the first save.
# =============================================================================

referia_config_version: 2
title: "Framing lenses (subject grain)"
description: >
  Fit lenses on the VQ codebook from 03_cluster, then Propose split /
  Confirm / Undo / Reset. Soft membership is MPPCA responsibilities
  controlled by σ².
date: 2026-12-17
seq: 40

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/04_grain
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: parquet
  index: Name
  filename: codebook.parquet
  directory: _data/corpus

output:
  type: yaml
  index: Name
  filename: scores.yml
  directory: _data/corpus
  strict_columns: false
  columns:
    - focus_topic
    - selected_phrase
    - topic_keys
    - topic_labels
    - topic_parent
    - topic_tree
    - responsibilities
    - uq_by_topic
    - uq_spec
    - pending_proposal
    - split_undo
    - notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** `_data/corpus/codebook.parquet` (VQ codebook from
      `03_cluster`), loaded as one grain row. Output is
      `_data/corpus/scores.yml` (responsibilities `R`, planes, labels).

      **Assess.** Seed fit is k=1. **Propose split** / Confirm / Undo /
      Reset explore how the codebook factors, without yet asking whether
      the dialogues share structure.

      **Address.** Named lenses and σ² soft membership are the paper's
      cluster → framing-lens step, read by `05_shared`.

  - liquid: |
      ## Paper reconstruction

      > A further LLM call groups the 75 cluster labels … into between 8
      > and 12 higher-level framing lenses. … Each lens is modelled as a
      > Gaussian fitted to the centroids of its member clusters through
      > probabilistic PCA, with a shared noise variance (σ²) selected on
      > a stability curve.

      **Gap.** The LLM grouping of cluster labels (and its five-run
      stability check) has no admitted compute, and `03_cluster` does not
      yet label clusters. This page fits the PPCA lens geometry directly
      on the codebook. Table 5 lens names are kept in `parameters.yml`
      for comparison.

  - liquid: |
      ## Store status

      **Parameters** `{% if store_status.parameters.exists %}{{ store_status.parameters.path }}{% else %}absent — _data/04_grain/parameters.yml{% endif %}`

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.size_human }}{% else %}absent — run 03_cluster, then Save{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.mtime }} · {{ store_status.output.size_human }}{% else %}absent — Save after the seed fit writes scores.yml{% endif %}`

  - liquid: |
      ## Lenses

      Lenses on the **VQ codebook**, not the raw phrases: each codebook
      cell is one point (or mass-weighted; see Lens weights). The figure
      shows the focus topic; click a point to pin a codebook phrase.

      <p><b>Topics:</b>
      {% for key in topic_keys %}{{ topic_labels[key] | default: key }}{% assign p = topic_parent[key] %}{% if p %}{% assign live_p = false %}{% for k2 in topic_keys %}{% if topic_labels[k2] == p %}{% assign live_p = true %}{% endif %}{% endfor %}{% if live_p %} ← {{ p }}{% endif %}{% endif %}{% unless forloop.last %}; {% endunless %}{% endfor %}
      </p>

      {% if pending_proposal and pending_proposal.kind == "split" %}
      <p class="status-ok"><b>Pending split:</b>
      {{ pending_proposal.parent }} → k={{ pending_proposal.k_before }}→{{ pending_proposal.k_after }},
      focus={{ pending_proposal.focus }}. Confirm or Undo.</p>
      {% endif %}

  - type: Dropdown
    field: focus_topic
    args:
      description: Focus topic
      options_field: topic_keys
      options_labels_field: topic_labels
      options: ["T0"]

  - type: PlotlyFigure
    field: uq_spec
    figure_source:
      map_field: uq_by_topic
      key_field: focus_topic
    "on":
      click_point:
        - set_field: selected_phrase
          from: customdata.phrase
    size:
      mode: container
      observe: true
      aspect_ratio: 4/3

  - type: Section
    title: MPPCA split
    visible_if:
      field: cluster_method
      equals: mppca
    args:
      collapse: false
    entries:
      - type: PopulateButton
        field: _propose_split
        visible_if:
          field: pending_proposal
          not: true
        args:
          description: Propose split
          target: uq_spec
          compute:
            function: subject_grain_propose_split
            field:
              - uq_spec
              - uq_by_topic
              - topic_keys
              - responsibilities
              - focus_topic
              - topic_labels
              - topic_parent
              - topic_tree
              - pending_proposal
              - split_undo
            refresh: true
            row_args:
              embeddings: codebook_embeddings
              responsibilities: responsibilities
              phrases: codebook_phrases
              focus_topic: focus_topic
              sigma2: sigma2
              em_accept: em_accept
              topic_labels: topic_labels
              topic_parent: topic_parent
              label_model: label_model
              label_prompt: label_prompt
              n_exemplars: n_exemplars
              cluster_method: cluster_method

      - type: PopulateButton
        field: _confirm_split
        visible_if: pending_proposal
        args:
          description: Confirm split
          target: uq_spec
          compute:
            function: subject_grain_confirm_split
            field:
              - uq_spec
              - uq_by_topic
              - pending_proposal
              - split_undo
            refresh: true
            row_args:
              pending_proposal: pending_proposal

      - type: PopulateButton
        field: _undo_split
        visible_if: pending_proposal
        args:
          description: Undo split
          target: uq_spec
          compute:
            function: subject_grain_undo_split
            field:
              - uq_spec
              - uq_by_topic
              - topic_keys
              - responsibilities
              - focus_topic
              - topic_labels
              - topic_parent
              - topic_tree
              - pending_proposal
              - split_undo
            refresh: true
            row_args:
              split_undo: split_undo
              embeddings: codebook_embeddings
              phrases: codebook_phrases
              sigma2: sigma2

  - type: PopulateButton
    field: _fit_grain
    args:
      description: Fit grain (overwrites R)
      target: uq_spec
      compute:
        function: subject_grain_fit
        field:
          - responsibilities
          - uq_by_topic
          - uq_spec
          - topic_keys
          - topic_labels
          - topic_parent
          - topic_tree
          - focus_topic
        refresh: true
        row_args:
          embeddings: codebook_embeddings
          phrases: codebook_phrases
          cluster_method: cluster_method
          n_clusters: n_clusters
          sigma2: sigma2
          sigma2_mode: sigma2_mode
          em_accept: em_accept
          seed: seed
          kmeans_init: kmeans_init
          kmeans_n_init: kmeans_n_init
          kmeans_max_iter: kmeans_max_iter
          agglo_linkage: agglo_linkage
          agglo_metric: agglo_metric
          lens_weight: lens_weight
          vq_mass: vq_mass
        args:
          force_refit: true

  - type: PopulateButton
    field: _reset_grain
    args:
      description: Reset / refit
      target: uq_spec
      compute:
        function: subject_grain_reset
        field:
          - responsibilities
          - uq_by_topic
          - uq_spec
          - topic_keys
          - topic_labels
          - topic_parent
          - topic_tree
          - focus_topic
          - pending_proposal
          - split_undo
          - selected_phrase
        refresh: true
        row_args:
          embeddings: codebook_embeddings
          phrases: codebook_phrases
          cluster_method: cluster_method
          n_clusters: n_clusters
          sigma2: sigma2
          sigma2_mode: sigma2_mode
          em_accept: em_accept
          seed: seed
          kmeans_init: kmeans_init
          kmeans_n_init: kmeans_n_init
          kmeans_max_iter: kmeans_max_iter
          agglo_linkage: agglo_linkage
          agglo_metric: agglo_metric
          lens_weight: lens_weight
          vq_mass: vq_mass
        args:
          force_refit: true

review:
  # Seed k=1 when scores are empty; skips when stored R matches the codebook.
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true
      - function: subject_grain_fit
        field:
          - responsibilities
          - uq_by_topic
          - uq_spec
          - topic_keys
          - topic_labels
          - topic_parent
          - topic_tree
          - focus_topic
        refresh: true
        row_args:
          embeddings: codebook_embeddings
          phrases: codebook_phrases
          cluster_method: cluster_method
          n_clusters: n_clusters
          sigma2: sigma2
          sigma2_mode: sigma2_mode
          em_accept: em_accept
          seed: seed
          kmeans_init: kmeans_init
          kmeans_n_init: kmeans_n_init
          kmeans_max_iter: kmeans_max_iter
          agglo_linkage: agglo_linkage
          agglo_metric: agglo_metric
          lens_weight: lens_weight
          vq_mass: vq_mass
          responsibilities: responsibilities
          uq_by_topic: uq_by_topic
          uq_spec: uq_spec
          topic_keys: topic_keys
          topic_labels: topic_labels
          topic_parent: topic_parent
          topic_tree: topic_tree
          focus_topic: focus_topic
        args:
          k: 1
          force_refit: false

  - type: Markdown
    field: selected_phrase
    liquid: |
      **Selected phrase**

      {{ selected_phrase }}

  - type: SaveButton
  - type: ReloadButton
    field: _reload
    args:
      description: Reload grain

  - type: Section
    title: Lens weights
    entries:
      - type: Markdown
        liquid: |
          **Why two weights?** VQ already collapsed nearby phrases into
          cells. A lens can treat each cell as **one neighbourhood**
          (`uniform`, default) or pull toward **large cells** (`mass` =
          phrase count in the cell). Agglomerative has no sample weights:
          mass + agglomerative errors.
      - type: Dropdown
        field: lens_weight
        args:
          description: Lens geometry (uniform = each cluster one point; mass = weight by phrase count)
          options: ["uniform", "mass"]

  - type: Section
    title: Grain method
    entries:
      - type: Markdown
        liquid: |
          **Fit grain** overwrites responsibilities, labels, and figures.
          MPPCA seeds at k=1 then Propose. k-means and agglomerative use
          *Number of clusters*. Ward linkage requires Euclidean metric.
      - type: Dropdown
        field: cluster_method
        args:
          description: Grain method
          options: ["mppca", "kmeans", "agglomerative"]
      - type: BoundedIntText
        field: n_clusters
        args:
          description: Number of clusters (k-means / agglomerative; ignored by MPPCA seed)
          min: 1
          max: 40
      - type: Dropdown
        field: kmeans_init
        visible_if:
          field: cluster_method
          equals: kmeans
        args:
          description: k-means init
          options: ["k-means++", "random"]
      - type: BoundedIntText
        field: kmeans_n_init
        visible_if:
          field: cluster_method
          equals: kmeans
        args:
          description: k-means n_init
          min: 1
          max: 20
      - type: BoundedIntText
        field: kmeans_max_iter
        visible_if:
          field: cluster_method
          equals: kmeans
        args:
          description: k-means max iter
          min: 10
          max: 1000
      - type: Dropdown
        field: agglo_linkage
        visible_if:
          field: cluster_method
          equals: agglomerative
        args:
          description: Agglomerative linkage
          options: ["ward", "complete", "average", "single"]
      - type: Dropdown
        field: agglo_metric
        visible_if:
          field: cluster_method
          equals: agglomerative
        args:
          description: Agglomerative metric (ward requires euclidean)
          options: ["euclidean", "cosine"]

  - type: Section
    title: EM parameters
    visible_if:
      field: cluster_method
      equals: mppca
    entries:
      - type: Dropdown
        field: sigma2_mode
        args:
          description: σ² mode
          options: ["fixed", "profile"]
      - type: BoundedFloatText
        field: sigma2
        args:
          description: σ²
          min: 0.0001
          max: 2.0
          step: 0.01
      - type: BoundedIntText
        field: em_accept
        args:
          description: EM accept
          min: 1
          max: 50
      - type: BoundedIntText
        field: em_preview
        args:
          description: EM preview
          min: 0
          max: 50

  - type: Section
    title: LLM topic naming
    entries:
      - type: BoundedIntText
        field: n_exemplars
        args:
          description: Phrases used to name each topic
          min: 1
          max: 40
      - type: Textarea
        field: label_prompt
        args:
          description: Label prompt (must include <<PHRASES>>)
          rows: 6
      - type: Dropdown
        field: label_model
        args:
          description: Label model (stub = offline; Propose never calls an LLM)
          options: ["gpt-4.1-mini", "gpt-4o-mini", "stub"]

  - type: Markdown
    field: topic_tree
    liquid: |
      **Topics**

      {{ topic_tree }}

  - type: Textarea
    field: notes
    args:
      description: Grain notes
---

# Framing lenses (subject grain)

Fit lenses on the VQ codebook from `03_cluster`, then Propose split /
Confirm / Undo / Reset. The write-up's LLM grouping of cluster labels is
not yet available as admitted compute; see the Paper reconstruction note.
