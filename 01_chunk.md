---
layout: referia
permalink: /01_chunk/
# =============================================================================
# Dialogue analyser — 01 segment inherited corpus sources, explode to units
# =============================================================================
#
# Stores
# ------
#   inherit       00_fetch.md (sources.yml + corpus_metadata.yml + constants)
#   parameters    _data/01_chunk/parameters.yml
#   cache         _data/01_chunk/_chunk_cache.yml.gz
#   output        _data/corpus/chunks.yml (unit grain; read by 02_extract)
#
# Segmentation: segment_source, which calls lynguine document_segment /
# pub_dialogue.v1 (body_chunks) and records the hash of the file it read.
# check_source_current re-segments a report whose file has changed (CIP-0005).
# Write-up: paragraph chunks; split/repack >500 words; drop <40 words or
# <80 chars; sparse-text sentence fallback.
# =============================================================================

referia_config_version: 2
title: "Public dialogue sources — segment & explode"
description: >
  Access (+ Assess grain). Inherit the 73 UK public-dialogue sources and
  their year and technology label from 00_fetch, segment PDFs and converted web markdown with
  pub_dialogue.v1 (aspect body_chunks), and explode to one chunk row per unit.
date: 2026-12-21
seq: 10

inherit:
  directory: .
  filename: 00_fetch.md
  ignore:
    - viewer
    - localpdf
    - filters
    - sort
    - display

display:
  layout: inline_list
  detail_field: units
  list_page_size: 5
  list_paging: append
  detail_max_items: 40
  detail_text_chars: 280

parameters:
  type: yaml
  directory: _data/01_chunk
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

cache:
  type: yaml
  filename: _chunk_cache.yml.gz
  directory: _data/01_chunk
  index: Name
  compress: gzip
  strict_columns: false
  columns:
    - units
    - source_sha256
    - store_status
    - segment_path
    - segment_reader
    - chunk_notes
    - refresh_segment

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
      - year
      - technology
      - doc_id
      - source_sha256
      - source_current
  columns:
    - unit_id
    - text
    - chunk_index
    - word_count
    - chunking_method
    - doc_id
    - Name
    - filename
    - strategy
    - year
    - technology
    - source_sha256
    - source_current
    - segment_strategy
    - aspect
    - source_path
    - segmentation
    - text_layer

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop: **Access** of the files inherited from `00_fetch`, then a
      short **Assess** of grain and coverage. This page does not Address the
      shared-structure or AI-fingerprint questions.

      **Access.** Data: 73 UK public-dialogue reports under `files/` (67 PDFs in
      `pdfs/`, 6 web pages converted to markdown in `html/`), inherited from
      `00_fetch` (`_data/corpus/sources.yml` + `_data/corpus/corpus_metadata.yml`,
      including stable `doc_id: <Name>.pdf`). `segment_target` maps each row's
      `kind` and `filename` to `segment_path` (`pdfs/<file>.pdf` with
      `segment_reader: pdf` or `html/<Name>.md` with `segment_reader: markdown`),
      then `segment_source` segments with `pub_dialogue.v1` and **Save**
      explodes units to `_data/corpus/chunks.yml`.

      **Assess.** Chunks under 40 words or 80 characters are excluded by
      the strategy. Sparse PDF text falls back to sentence packing.

      **Address.** None. Segmentation unitises the corpus.

  - liquid: |
      ## Paper reconstruction

      Independent reconstruction. Tweaks: `_data/01_chunk/parameters.yml`.

      > Reports were segmented into paragraph-level chunks. Paragraphs over
      > 500 words were split at sentence boundaries and repacked; chunks
      > under 40 words or 80 characters were excluded. Where PDF text
      > coverage was sparse, the segmenter fell back to sentence packing.

  - liquid: |
      ## Store status

      **Upstream** `inherited from 00_fetch (sources.yml + corpus_metadata.yml){% if store_status.input.n_rows %} · {{ store_status.input.n_rows }} documents{% endif %}`

      **Cache** `{% if store_status.cache.exists %}{{ store_status.cache.path }} · {{ store_status.cache.mtime }} · {{ store_status.cache.size_human }}{% else %}absent (optional; Segment writes units here){% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.n_rows }} rows{% else %}absent — Save explodes chunks.yml{% endif %}`

      ## What this page is

      Each **row is one corpus source** inherited from `00_fetch` (73 reports).
      **Segment** splits a source (`segment_path`, `segment_reader`) into
      paragraph units and greys once that source has units; check **Refresh
      segment** to run it again. **Segment all** skips sources already
      segmented; **Refresh all** re-segments every visible source. Expand
      **Units** to read chunk text. A report whose file has changed since it
      was segmented is ticked for **Refresh segment** automatically, and a run
      stops if any stored unit came from another file. **Save** writes the cache and exploded
      `_data/corpus/chunks.yml`.

compute:
  # The hash recorded with the units against the file now in files/. Runs for
  # every row on load, so `referia run` re-segments a replaced report.
  - function: check_source_current
    field:
      - source_current
      - refresh_segment
    refresh: true
    row_args:
      name: Name
      filename: filename
      kind: kind
      root: root
      source_sha256: source_sha256
      refresh_segment: refresh_segment

execute:
  - _segment

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true
      - function: segment_target
        field:
          - segment_path
          - segment_reader
        refresh: true
        row_args:
          name: Name
          filename: filename
          kind: kind

  - type: Section
    title: Segment store
    args:
      collapse: false
    entries:
      - type: HTML
        args:
          value: >
            <p class="chrome-hint"><strong>Segment all</strong> runs every
            visible row that has no units yet. <strong>Refresh all</strong>
            re-segments every visible row, including ones already segmented.
            Per-row <strong>Segment</strong> greys once a row has units; check
            <strong>Refresh segment</strong> to run it again. Expand
            <strong>Units</strong> on a row to inspect chunks.
            <strong>Save</strong> writes the cache and explodes
            <code>chunks.yml</code>.</p>
      - type: PopulateButton
        field: _refresh_segment
        args:
          description: Refresh all
          skip_filled: false
          target: units
          compute: &segment_compute
            function: segment_source
            field:
              - units
              - source_sha256
              - source_current
            refresh: true
            row_args:
              path: segment_path
              reader: segment_reader
              strategy: chunk_strategy
              aspect: chunk_aspect
              root: root
              min_chunk_words: min_chunk_words
              min_chunk_chars: min_chunk_chars
              max_chunk_words: max_chunk_words
              on_sparse_text: on_sparse_text
              sentence_fallback_target_words: sentence_fallback_target_words
              sentence_fallback_min_paragraphs: sentence_fallback_min_paragraphs
              min_text_coverage: min_text_coverage
              filter_chrome: filter_chrome
      - type: ReloadButton
        field: _reload
        args:
          description: Reload segment

  - type: PopulateButton
    field: _segment
    args:
      description: Segment
      once: true
      refresh_if: refresh_segment
      once_blocked: Already segmented. Check Refresh segment to run again.
      target: units
      compute: *segment_compute

  - type: Checkbox
    field: refresh_segment
    args:
      description: Refresh segment

  - type: Dropdown
    field: chunk_strategy
    args:
      description: Segment strategy
      options:
        - pub_dialogue.v1
        - auto

  - type: SaveButton

  - type: Textarea
    field: chunk_notes
    args:
      description: Segment notes

# CIP-0030 checks. The chunk count is from the write-up, which covered 66
# reports; on_fail: stop because 02_extract is the first paid LLM stage.
checks:
  - name: chunks not from the current file
    store: _data/corpus/chunks.yml
    where: {source_current: false}
    measure: rows
    max: 0
    on_fail: stop
    source: "CIP-0005: replaced files were analysed from their old text"
  - name: chunks without a file hash
    store: _data/corpus/chunks.yml
    measure: missing
    column: source_sha256
    max: 0
    on_fail: stop
    source: "CIP-0005: every unit records the file it was read from"
  - name: reports
    store: _data/corpus/chunks.yml
    measure: distinct
    column: doc_id
    expect: 73
    on_fail: stop
    source: "CIP-0005, section 1 (73 reports, each with at least one chunk)"
  - name: chunks
    store: _data/corpus/chunks.yml
    measure: rows
    expect: 10047
    tolerance: 0.2
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Data and text preparation (10,047 chunks)"
  - name: chunks without text
    store: _data/corpus/chunks.yml
    measure: missing
    column: text
    max: 0
    on_fail: stop
    source: every chunk must carry text to extract from

---

# Public dialogue sources — segment & explode

Access (+ Assess grain). Inherit the 73 UK public-dialogue sources and their
metadata from `00_fetch`, segment with `pub_dialogue.v1`, and explode to
`_data/corpus/chunks.yml`.
