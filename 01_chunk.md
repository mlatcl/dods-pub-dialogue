---
layout: referia
permalink: /01_chunk/
# =============================================================================
# Dialogue analyser — 01 catalog, segment, explode
# =============================================================================
#
# Stores
# ------
#   parameters    _data/01_chunk/parameters.yml
#   input         _data/corpus/documents.yml
#   cache         _data/01_chunk/_chunk_cache.yml.gz
#   output        _data/corpus/chunks.yml
#
# Segmentation: lynguine document_segment / pub_dialogue.v1 (body_chunks).
# Write-up: paragraph chunks; split/repack >500 words; drop <40 words or
# <80 chars; sparse-text sentence fallback → target ~10,047 chunks.
#
# UI template: dods-ai-dialogue/01_chunk.md (detail_field: units, Save, notes).
# Large PDFs: list_page_size + detail_max_items / detail_text_chars keep the
# Units <details> expandable without freezing the browser.
# =============================================================================

referia_config_version: 2
title: "Public dialogue PDFs — catalog, segment, explode"
description: >
  Access (+ Assess grain). Catalog 66 UK public-dialogue reports (59 PDFs and 7 web pages read as markdown, CIP-0001), segment with
  pub_dialogue.v1 (aspect body_chunks), explode to one chunk row per unit.
date: 2026-12-17
seq: 10

display:
  layout: inline_list
  detail_field: units
  list_page_size: 5
  list_paging: append
  detail_max_items: 40
  detail_text_chars: 280

constants:
  type: yaml
  directory: _data/corpus
  filename: constants.yml
  index: index
  select: pub-dialogue-v1

parameters:
  type: yaml
  directory: _data/01_chunk
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: yaml
  filename: documents.yml
  directory: _data/corpus
  index: Name

cache:
  type: yaml
  filename: _chunk_cache.yml.gz
  directory: _data/01_chunk
  index: Name
  compress: gzip
  strict_columns: false
  columns:
    - units
    - store_status

output:
  type: yaml
  filename: chunks.yml
  directory: _data/corpus
  index: unit_id
  strict_columns: false
  explode:
    field: units
    inherit:
      - Name
      - filename
      - reader
      - strategy
      - year
      - technology
      - doc_id
  columns:
    - unit_id
    - text
    - chunk_index
    - word_count
    - chunking_method
    - doc_id
    - Name
    - filename
    - reader
    - strategy
    - year
    - technology
    - segment_strategy
    - aspect
    - source_path
    - segmentation
    - text_layer

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop: **Access** of the files, then a short **Assess** of
      grain and coverage. This page does not Address the shared-structure
      or AI-fingerprint questions.

      **Access.** Data: 66 UK public-dialogue reports under `files/` (59 PDFs in `pdfs/`, 7 web pages converted to markdown in `html/`), rostered
      in `_data/corpus/documents.yml` (one row per file). Segment with
      lynguine `document_segment` strategy `pub_dialogue.v1`, aspect
      `body_chunks`, then explode to `_data/corpus/chunks.yml`.

      **Assess.** Chunks under 40 words or 80 characters are excluded by
      the strategy. Sparse PDF text falls back to sentence packing.
      A good reconstruction targets **10,047** chunks (47.6% from AI reports).

      **Address.** None. Segmentation unitises the corpus.

  - liquid: |
      ## Paper reconstruction

      Independent reconstruction. Tweaks: `parameters.yml`.

      > Reports were segmented into paragraph-level chunks. Paragraphs over
      > 500 words were split at sentence boundaries and repacked; chunks
      > under 40 words or 80 characters were excluded. Where PDF text
      > coverage was sparse, the segmenter fell back to sentence packing
      > (46 of 10,047 chunks).

  - liquid: |
      ## Store status

      **Cache** `{% if store_status.cache.exists %}{{ store_status.cache.path }} · {{ store_status.cache.mtime }} · {{ store_status.cache.size_human }}{% else %}absent (optional; Segment writes units here){% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.n_rows }} rows{% else %}absent — Save explodes chunks.yml{% endif %}`

      ## What this page is

      Each **row is one PDF** from `_data/corpus/documents.yml` (66 files).
      **Segment** splits a file into paragraph units; **Segment all** does
      the filtered set. Expand **Units** to read chunk text (listing caps
      how many units and how much body text are inlined so large PDFs stay
      usable — full text is in the cache / exploded `chunks.yml`).
      **Save** writes the cache and exploded `_data/corpus/chunks.yml`.
      Once that output exists you may delete the cache.

      After a good run you should see about **10,047** units across the
      corpus. Page size is small because public-dialogue PDFs yield
      hundreds of chunks each.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Segment store
    args:
      collapse: false
    entries:
      - type: HTML
        args:
          value: >
            <p class="chrome-hint"><strong>Segment all</strong> runs every
            visible row that has no units yet. Expand <strong>Units</strong>
            on a row to inspect chunks. <strong>Save</strong> writes the
            cache and explodes <code>chunks.yml</code>.</p>
      - type: ReloadButton
        field: _reload
        args:
          description: Reload segment

  - type: PopulateButton
    field: _segment
    args:
      description: Segment
      target: units
      compute:
        function: document_segment
        field: units
        refresh: true
        row_args:
          path: filename
          reader: reader
          strategy: strategy
          min_chunk_words: min_chunk_words
          min_chunk_chars: min_chunk_chars
          max_chunk_words: max_chunk_words
          on_sparse_text: on_sparse_text
          sentence_fallback_target_words: sentence_fallback_target_words
          sentence_fallback_min_paragraphs: sentence_fallback_min_paragraphs
          min_text_coverage: min_text_coverage
          filter_chrome: filter_chrome
        args:
          aspect: body_chunks
          root: files

  - type: Dropdown
    field: strategy
    args:
      description: Segment strategy
      options:
        - pub_dialogue.v1
        - auto

  - type: SaveButton

  - type: Textarea
    field: notes
    args:
      description: Catalog notes
---

# Public dialogue PDFs — catalog, segment, explode

Access (+ Assess grain). Catalog the 66 UK public-dialogue PDFs, segment
with `pub_dialogue.v1`, explode to `_data/corpus/chunks.yml`.
