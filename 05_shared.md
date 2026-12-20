---
layout: referia
permalink: /05_shared/
# UI template: dods-ai-dialogue/05_distance.md (side_by_side, Store status, Save).
referia_config_version: 2
title: "Shared structure / cross-cutting themes"
description: >
  Technology-equalised cluster prominence; cross-cutting coverage rule;
  permutation test of technology structure.
date: 2026-12-17
seq: 50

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
  directory: _data/05_shared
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
  filename: shared_structure.yml
  directory: _data/corpus
  index: cluster_id
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Cluster assignments from `03_cluster`.

      **Assess.** Technology-equalised prominence and permutation nulls
      characterise shared coverage without yet answering the AI
      fingerprint question.

      **Address.** Write-up question 1: shared structure / cross-cutting
      themes across technologies.

  - liquid: |
      ## Paper reconstruction

      Relative prominence per technology (equal tech weight). A cluster
      has substantive presence in a technology if prominence ≥ half its
      cross-technology mean. Cross-cutting if present in at least
      ceil(0.5 × T) technologies (six of eleven). Reference distribution
      from 1,000 permutations of technology labels (document counts kept).

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 03_cluster{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Compute shared structure{% endif %}`

      ## What this page is

      Corpus-level Address of shared structure. **Compute shared
      structure** overwrites `shared_structure.yml`. **Save** persists
      notes / parameters.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Shared structure
    entries:
      - type: PopulateButton
        field: _shared
        args:
          description: Compute shared structure
          compute:
            function: compute_shared_structure
            field: shared_status
            refresh: true
            args:
              assignments_path: _data/corpus/cluster_assignments.parquet
              output_path: _data/corpus/shared_structure.yml
            row_args:
              crosscut_tech_fraction: crosscut_tech_fraction
              n_permutations: n_permutations
      - type: ReloadButton
        field: _reload
        args:
          description: Reload shared
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Shared-structure notes
---

# Shared structure / cross-cutting themes

Address question 1 from the write-up.
