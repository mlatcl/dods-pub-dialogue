---
layout: referia
permalink: /07_fingerprint/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "AI fingerprint"
description: >
  AI vs non-AI cluster and lens prominence gaps under technology-weighted,
  pooled, and document-weighted baselines.
date: 2026-12-17
seq: 70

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
  directory: _data/07_fingerprint
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: yaml
  filename: shared_structure.yml
  directory: _data/corpus
  index: cluster_id

output:
  type: yaml
  filename: ai_fingerprint.yml
  directory: _data/corpus
  index: cluster_id
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Shared structure + assignments + soft weights.

      **Assess.** Baseline variants (technology-weighted, pooled,
      document-weighted) characterise sensitivity of the gap.

      **Address.** Write-up question 2: distinctive AI fingerprint.

  - liquid: |
      ## Paper reconstruction

      Compare AI phrase shares to non-AI baselines at cluster and lens
      level. Primary baseline is technology-weighted; also pooled and
      document-weighted. Report percentage-point gaps.

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 05_shared{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Compute AI fingerprint{% endif %}`

      ## What this page is

      Corpus-level Address of the AI fingerprint. **Compute AI
      fingerprint** overwrites `ai_fingerprint.yml`. **Save** persists
      notes.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: AI fingerprint
    entries:
      - type: PopulateButton
        field: _fingerprint
        args:
          description: Compute AI fingerprint
          compute:
            function: compute_ai_fingerprint
            field: fingerprint_status
            refresh: true
            args:
              assignments_path: _data/corpus/cluster_assignments.parquet
              soft_weights_path: _data/corpus/lens_soft_weights.parquet
              output_path: _data/corpus/ai_fingerprint.yml
            row_args:
              baselines: baselines
              ai_label: ai_label
      - type: ReloadButton
        field: _reload
        args:
          description: Reload fingerprint
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Fingerprint notes
---

# AI fingerprint

Address question 2 from the write-up.
