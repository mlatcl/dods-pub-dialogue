---
layout: referia
permalink: /02_embed/
# =============================================================================
# Dialogue analyser — 02 embed + pack
# =============================================================================
#
# Stores
# ------
#   inherit       02_extract.md (chunks.yml + extracts.parquet + constants)
#   parameters    _data/02_embed/parameters.yml
#   output        _data/corpus/embeds.parquet
#   pack          _data/corpus/records.parquet (corpus grain; read by 03_cluster)
#
# Write-up: text-embedding-3-large, then L2-normalise.
# Compute: merge_phrase_lists, llm_embed_extraction_phrases (vongole CIP-0008).
# =============================================================================

referia_config_version: 2
title: "Embed phrases & pack corpus"
description: >
  Inherit unit chunks and extracted phrases from 02_extract, embed retained
  concern and benefit phrases with text-embedding-3-large, L2-normalise, keep
  per-unit vectors in embeds.parquet, and pack records.parquet for clustering.
date: 2026-12-21
seq: 25

inherit:
  directory: .
  filename: 02_extract.md
  ignore:
    - viewer
    - cache
    - filters
    - sort
    - display

display:
  layout: inline_list
  detail_field: extraction_phrases
  list_page_size: 25
  list_paging: append
  detail_max_items: 40
  detail_text_chars: 200

parameters:
  type: yaml
  directory: _data/02_embed
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

# One row per unit; extraction_phrases carries the vectors, so a reload
# shows what is already embedded. records.parquet is a view packed from it.
output:
  type: parquet
  filename: embeds.parquet
  directory: _data/corpus
  index: unit_id
  strict_columns: false
  columns:
    - extraction_phrases
    - embed_notes

pack:
  type: parquet
  filename: records.parquet
  directory: _data/corpus
  index: Name
  explode:
    field: extraction_phrases
    index: phrase_id
    inherit:
      - unit_id
      - doc_id
      - filename
      - technology
      - technology_data_split
      - year
  pack:
    drop_incomplete: true
    columns:
      phrases: phrase
      embeddings: embedding
      doc_ids: doc_id
      source_files: filename
      technologies: technology
      technologies_data_split: technology_data_split
      years: year
      kinds: kind
      unit_ids: unit_id
      phrase_ids: phrase_id
    index_value: corpus

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop on each unit: Access the extract via `inherit` from
      `02_extract`, Address the embedding, Access the pack.

      **Access.** Data: inherited from `02_extract` (`chunks.yml` +
      `extracts.parquet`). Embed & pack writes `_data/corpus/embeds.parquet`
      and `_data/corpus/records.parquet`.

      **Assess.** None here beyond packing completeness.

      **Address.** Embedding model choice is an analysis knob for later
      clustering; default matches the write-up (`text-embedding-3-large`).

  - liquid: |
      ## Paper reconstruction

      Independent reconstruction of the embedding step. Tweaks:
      `parameters.yml`.

      > Phrases are embedded with text-embedding-3-large, then L2-normalised.

  - liquid: |
      ## Store status

      **Upstream** `inherited from 02_extract (chunks.yml + extracts.parquet){% if store_status.input.n_rows %} · {{ store_status.input.n_rows }} units{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Embed then Save writes embeds.parquet.{% endif %}`

      **Pack** `{% if store_status.pack.exists %}{{ store_status.pack.path }} · {{ store_status.pack.size_human }}{% else %}absent — Embed then Save writes records.parquet.{% endif %}`

      ## What this page is

      Each **row is one unit** inherited from `02_extract`. **Embed** writes
      vectors onto each unit's merged phrase list; **Save** writes
      `embeds.parquet` (one row per unit, vectors included) and packs
      `records.parquet` from it for `03_cluster`. **Embed all** skips units
      already embedded; check **Refresh embed** or use **Refresh all** to
      overwrite.
      {% if store_status.llm_diskcache.exists %}
      **LLM diskcache** `{{ store_status.llm_diskcache.path }}` — {{ store_status.llm_diskcache.label }}
      {% endif %}

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true
      # One phrase list per unit (concerns then benefits) so a single-field
      # explode gives one row per phrase. refresh: false keeps embeddings
      # already written onto extraction_phrases.
      - function: merge_phrase_lists
        field: extraction_phrases
        refresh: false
        row_args:
          concern_phrases: concern_phrases
          benefit_phrases: benefit_phrases

  - type: Section
    title: Embed parameters
    entries:
      - type: HTML
        args:
          value: >
            <p class="chrome-hint"><strong>Embed</strong> inherits extracted
            phrases from <code>02_extract</code>. <strong>Embed all</strong>
            writes vectors onto every visible unit that has phrases and is not
            yet embedded.</p>
      - type: Dropdown
        field: embedding_model
        args:
          description: Embedding model
          options:
            - text-embedding-3-large
            - text-embedding-3-small
      - type: Checkbox
        field: l2_normalise
        args:
          description: L2-normalise embeddings

  - type: Section
    title: Embed store
    args:
      collapse: false
    entries:
      - type: HTML
        args:
          value: >
            <p class="chrome-hint"><strong>Refresh all</strong> re-embeds
            every visible unit that has phrases, including ones already
            embedded. <strong>Reload embed</strong> discards unsaved
            edits and re-reads the extract and packed stores.</p>
      - type: PopulateButton
        field: _refresh_embed
        args:
          description: Refresh all
          skip_filled: false
          skip_empty: extraction_phrases
          target: extraction_phrases
          filled_key: embedding
          compute: &embed_compute
            function: llm_embed_extraction_phrases
            field: extraction_phrases
            refresh: true
            row_args:
              extraction_phrases: extraction_phrases
              model: embedding_model
              l2_normalise: l2_normalise
            column_args:
              prefetch_concern: concern_phrases
              prefetch_benefit: benefit_phrases
      - type: ReloadButton
        field: _reload
        args:
          description: Reload embed

  - type: PopulateButton
    field: _embed
    args:
      description: Embed
      all: true
      once: true
      refresh_if: refresh_embed
      once_blocked: Already embedded. Check Refresh embed to run again.
      skip_empty: extraction_phrases
      filled_key: embedding
      target: extraction_phrases
      requires: extraction_phrases
      compute: *embed_compute

  - type: Checkbox
    field: refresh_embed
    args:
      description: Refresh embed

  - type: SaveButton

  - type: Textarea
    field: embed_notes
    args:
      description: Embed notes
---

# Embed phrases & pack corpus

Inherits `02_extract`, embeds concern and benefit phrases, writes
`embeds.parquet` and packs `records.parquet` for `03_cluster`.
