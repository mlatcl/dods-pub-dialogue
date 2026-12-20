---
layout: referia
permalink: /11_corpus_sensitivity/
# UI template: dods-ai-dialogue analysis stages (side_by_side, Store status, Save).
referia_config_version: 2
title: "Corpus & metadata sensitivity"
description: >
  Phrase-count floors per report; relative-prominence thresholds; drop
  singleton technologies; alternative AI/Data metadata split.
date: 2026-12-17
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
  type: yaml
  filename: document_distance.yml
  directory: _data/corpus
  index: doc_id

output:
  type: yaml
  filename: corpus_sensitivity.yml
  directory: _data/corpus
  index: check_id
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Distance / assignment stores + tech metadata.

      **Assess.** Floors, prominence thresholds, and metadata splits
      characterise sensitivity of earlier Address results.

      **Address.** Robustness checks from the write-up Robustness
      section.

  - liquid: |
      ## Paper reconstruction

      Repeat distance comparisons with min 20/50/100 phrases per report;
      prominence thresholds 25%/50%/75% of cross-tech mean; exclude
      technologies with fewer than three reports; recompute under
      AI/Data split metadata (29 AI + 12 Data).

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }}{% else %}absent — run 06_distance{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Run corpus / metadata sensitivity{% endif %}`

      ## What this page is

      Corpus-level robustness. **Run corpus / metadata sensitivity**
      overwrites `corpus_sensitivity.yml`. **Save** persists notes.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Corpus sensitivity
    entries:
      - type: PopulateButton
        field: _corpus_sens
        args:
          description: Run corpus / metadata sensitivity
          compute:
            function: run_corpus_sensitivity
            field: corpus_sens_status
            refresh: true
            args:
              assignments_path: _data/corpus/cluster_assignments.parquet
              metadata_path: _data/corpus/tech_metadata.xlsx
              data_split_path: _data/corpus/tech_metadata_data_split.xlsx
              output_path: _data/corpus/corpus_sensitivity.yml
            row_args:
              min_phrases_per_report: min_phrases_per_report
              relative_prominence_fractions: relative_prominence_fractions
              min_reports_per_tech: min_reports_per_tech
      - type: ReloadButton
        field: _reload
        args:
          description: Reload corpus sensitivity
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Corpus-sensitivity notes
---

# Corpus & metadata sensitivity

Robustness checks from the write-up Robustness section.
