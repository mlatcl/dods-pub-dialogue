---
layout: referia
permalink: /06_distance/
# UI template: dods-ai-dialogue/05_distance.md (side_by_side, Store status, Save).
referia_config_version: 2
title: "Report EMD / MDS / PERMANOVA"
description: >
  Report-level distributions over clusters; EMD with cosine ground cost
  on centroids; MDS; PERMANOVA and PERMDISP on technology groups.
date: 2026-12-17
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
  filename: cluster_assignments.parquet
  directory: _data/corpus
  index: phrase_id

output:
  type: yaml
  filename: document_distance.yml
  directory: _data/corpus
  index: doc_id
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop: Access document histograms, Assess geometry on those
      distributions (EMD / MDS / tests).

      **Access.** Assignments + codebook centroids.

      **Assess.** EMD geometry and dispersion tests characterise report
      space before the AI fingerprint Address.

      **Address.** Downstream stages read this geometry for fingerprint,
      temporal, and sensitivity questions.

  - liquid: |
      ## Paper reconstruction

      > … Earth Mover's Distance (EMD) … taking the **cosine distance
      > between cluster centroids** as the cost per unit of weight moved.
      > Classical multidimensional scaling (MDS) … PERMANOVA …
      > 9999 times … PERMDISP …

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 03_cluster{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Compute EMD / MDS / PERMANOVA{% endif %}`

      ## What this page is

      Corpus-level distance analysis. **Compute EMD / MDS / PERMANOVA**
      overwrites `document_distance.yml` and `document_emd.npy`.
      **Save** persists notes.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Document distance
    entries:
      - type: PopulateButton
        field: _distance
        args:
          description: Compute EMD / MDS / PERMANOVA
          compute:
            function: compute_document_emd
            field: distance_status
            refresh: true
            args:
              assignments_path: _data/corpus/cluster_assignments.parquet
              codebook_path: _data/corpus/codebook.parquet
              output_path: _data/corpus/document_distance.yml
              emd_matrix_path: _data/corpus/document_emd.npy
            row_args:
              ground_metric: ground_metric
              permanova_permutations: permanova_permutations
              run_permdisp: run_permdisp
              mds_components: mds_components
      - type: ReloadButton
        field: _reload
        args:
          description: Reload distance
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Distance notes
---

# Report EMD / MDS / PERMANOVA

Ground cost: cosine distance between L2-normalised cluster centroids
(write-up).
