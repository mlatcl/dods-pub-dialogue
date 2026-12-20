---
layout: referia
permalink: /08_temporal/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "Temporal dynamics (AI)"
description: >
  AI reports in three windows; normalised entropy; top-cluster prominence;
  PERMANOVA on report EMD for windows and ChatGPT split.
date: 2026-12-17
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
  type: yaml
  filename: document_distance.yml
  directory: _data/corpus
  index: doc_id

output:
  type: yaml
  filename: temporal.yml
  directory: _data/corpus
  index: window
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Document distance / EMD matrix from `06_distance`.

      **Assess.** Window entropy and prominence tracks characterise
      temporal coverage.

      **Address.** Write-up question 3: stability of AI themes over time.

  - liquid: |
      ## Paper reconstruction

      Windows 2017–2020 / 2021–2023 / 2024–2026. Normalised entropy of
      cluster shares within windows. Track top-10 cluster prominence.
      PERMANOVA on report-level EMD matrix for the three windows and for
      2017–2022 vs 2023–2026 (ChatGPT split).

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 06_distance{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Compute temporal analysis{% endif %}`

      ## What this page is

      Corpus-level Address of temporal dynamics. **Compute temporal
      analysis** overwrites `temporal.yml`. **Save** persists notes.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Temporal dynamics
    entries:
      - type: PopulateButton
        field: _temporal
        args:
          description: Compute temporal analysis
          compute:
            function: compute_temporal_dynamics
            field: temporal_status
            refresh: true
            args:
              assignments_path: _data/corpus/cluster_assignments.parquet
              emd_matrix_path: _data/corpus/document_emd.npy
              output_path: _data/corpus/temporal.yml
            row_args:
              windows: windows
              chatgpt_split: chatgpt_split
              top_n_clusters: top_n_clusters
              permanova_permutations: permanova_permutations
      - type: ReloadButton
        field: _reload
        args:
          description: Reload temporal
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Temporal notes
---

# Temporal dynamics (AI)

Address question 3 from the write-up.
