---
layout: referia
permalink: /02_embed/
# =============================================================================
# Dialogue analyser — 02 embed + pack
# =============================================================================
#
# Stores
# ------
#   parameters    _data/02_embed/parameters.yml
#   input         _data/corpus/extracts.parquet
#   output        _data/corpus/embeds.parquet (+ records.parquet pack)
#
# Write-up: text-embedding-3-large, then L2-normalise.
# UI template: dods-ai-dialogue/02_embed.md (detail, Save, Store status).
# Compute: merge_phrase_lists, llm_embed_extraction_phrases (vongole CIP-0008).
# =============================================================================

referia_config_version: 2
title: "Embed phrases & pack corpus"
description: >
  Embed retained concern and benefit phrases with text-embedding-3-large,
  L2-normalise, keep per-unit vectors in embeds.parquet, pack records
  for clustering.
date: 2026-12-17
seq: 25

display:
  layout: inline_list
  detail_field: extraction_phrases
  list_page_size: 25
  list_paging: append
  detail_max_items: 40
  detail_text_chars: 200

constants:
  type: yaml
  directory: _data/corpus
  filename: constants.yml
  index: index
  select: pub-dialogue-v1

parameters:
  type: yaml
  directory: _data/02_embed
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: parquet
  filename: extracts.parquet
  directory: _data/corpus
  index: unit_id

data:
  type: yaml
  filename: chunks.yml
  directory: _data/corpus
  index: unit_id
  select_columns:
    - unit_id
    - filename
    - year
    - technology
    - doc_id
    - text

# One row per unit; extraction_phrases carries the vectors, so a reload
# shows what is already embedded. records.parquet is a view packed from it.
output:
  type: parquet
  filename: embeds.parquet
  directory: _data/corpus
  index: unit_id
  strict_columns: false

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
      - filename
      - technology
      - year
  pack:
    drop_incomplete: true
    columns:
      phrases: phrase
      embeddings: embedding
      doc_ids: doc_id
      source_files: filename
      technologies: technology
      years: year
      kinds: kind
      unit_ids: unit_id
      phrase_ids: phrase_id
    index_value: corpus

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop on each unit: Access the extract, Address the
      embedding, Access the pack.

      **Access.** Data: `_data/corpus/extracts.parquet` from `02_extract`,
      joined to chunk identity from `_data/corpus/chunks.yml`. Embed &
      pack writes `_data/corpus/embeds.parquet` and
      `_data/corpus/records.parquet`.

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

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.n_rows }} rows{% else %}absent — run 02_extract Save.{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Embed then Save writes embeds.parquet.{% endif %}`

      **Pack** `{% if store_status.pack.exists %}{{ store_status.pack.path }} · {{ store_status.pack.size_human }}{% else %}absent — Embed then Save writes records.parquet.{% endif %}`

      ## What this page is

      Each **row is one unit** already extracted on `02_extract`. Expand
      **Concerns** / **Benefits** to read phrase text. **Embed** writes vectors onto each unit's merged phrase list;
      **Save** writes `embeds.parquet` (one row per unit, vectors
      included) and packs `records.parquet` from it for `03_cluster`. **Embed all** skips units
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
            <p class="chrome-hint"><strong>Embed</strong> needs
            <code>_data/corpus/extracts.parquet</code> from 02_extract.
            <strong>Embed all</strong> writes vectors onto every visible
            unit that has phrases and is not yet embedded.</p>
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
            # CIP-0008 bulk prefetch: the first row embeds every unique phrase
            # in the corpus (batched, threaded) and caches it; later rows read
            # the cache and make no request.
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
    field: notes
    args:
      description: Embed notes
---

# Embed phrases & pack corpus

Reads `extracts.parquet`, embeds concern and benefit phrases, writes
`embeds.parquet` / `records.parquet` for `03_cluster`.
