---
layout: referia
permalink: /02_embed/
# =============================================================================
# Dialogue analyser — 02 embed & explode phrases
# =============================================================================
#
# Stores
# ------
#   inherit       02_extract.md (chunks.yml + extracts.parquet + constants)
#   parameters    _data/02_embed/parameters.yml
#   cache         _data/02_embed/_embed_cache.parquet (unit grain; per-unit checkpoint)
#   output        _data/corpus/phrases.parquet (phrase grain; read by 03_cluster)
#
# Write-up: text-embedding-3-large, then L2-normalise.
# Compute: merge_phrase_lists, check_embed_out_of_date, llm_embed_extraction_phrases (CIP-0002),
# select_current_phrases (CIP-0005).
# =============================================================================

referia_config_version: 2
title: "Embed phrases & explode corpus"
description: >
  Inherit unit chunks and extracted phrases from 02_extract, embed retained
  concern and benefit phrases with text-embedding-3-large, L2-normalise, keep
  per-unit vectors in _embed_cache.parquet, and explode phrases.parquet for clustering.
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

# One row per unit; embedded_phrases carries the vectors in cache so reload
# shows what is already embedded and mid-batch Embed all flushes checkpoints
# without overwriting live extraction_phrases from 02_extract.
cache:
  type: parquet
  filename: _embed_cache.parquet
  directory: _data/02_embed
  index: unit_id
  strict_columns: false
  omit_columns:
    - extraction_phrases
    - current_phrases
    - store_status
  columns:
    - embedded_phrases
    - embed_notes
    - refresh_embed

output:
  type: parquet
  filename: phrases.parquet
  directory: _data/corpus
  index: phrase_id
  strict_columns: false
  explode:
    field: current_phrases
    index: phrase_id
    drop_incomplete: true
    inherit:
      - unit_id
      - doc_id
      - Name
      - filename
      - technology
      - year
  columns:
    - phrase_id
    - phrase
    - kind
    - embedding
    - chunk_id
    - quote
    - quote_support
    - verified
    - unit_id
    - doc_id
    - Name
    - filename
    - technology
    - year

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop on each unit: Access the extract via `inherit` from
      `02_extract`, Address the embedding, Access the exploded phrase table.

      **Access.** Data: inherited from `02_extract` (`chunks.yml` +
      `extracts.parquet`). **Save** writes the unit checkpoint
      `_data/02_embed/_embed_cache.parquet` and explodes complete phrase
      vectors to `_data/corpus/phrases.parquet`.

      **Assess.** None here beyond vector completeness before explode.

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

      **Cache** `{% if store_status.cache.exists %}{{ store_status.cache.path }} · {{ store_status.cache.size_human }}{% else %}absent — Embed checkpoints _embed_cache.parquet.{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · {{ store_status.output.size_human }} · {{ store_status.output.n_rows }} phrases{% else %}absent — Embed then Save writes phrases.parquet.{% endif %}`

      ## What this page is

      Each **row is one unit** inherited from `02_extract`. `extraction_phrases`
      reflects the current upstream phrases on every load; **Embed** writes
      vectors onto `embedded_phrases`; **Save** writes `_embed_cache.parquet`
      (one row per unit, vectors included) and explodes `current_phrases`, the
      extracted phrases that have a vector, to `phrases.parquet`
      (one row per embedded phrase) for `03_cluster`. Units whose extracted and
      embedded phrases differ are marked **Refresh embed** automatically so
      **Embed all** re-embeds them.
      {% if store_status.llm_diskcache.exists %}
      **LLM diskcache** `{{ store_status.llm_diskcache.path }}` — {{ store_status.llm_diskcache.label }}
      {% endif %}

compute:
  # Live phrase list per unit (concerns then benefits) refreshed from 02_extract
  # on load/reload and kept separate from cached embedded_phrases (CIP-0002).
  - function: merge_phrase_lists
    field: extraction_phrases
    refresh: true
    row_args:
      concern_phrases: concern_phrases
      benefit_phrases: benefit_phrases
  # What is exploded: the extracted phrases that have a vector. The cache can
  # hold phrases from an earlier extraction, because Embed skips a unit whose
  # extraction is now empty (CIP-0005). Embed runs this step again.
  - &current_phrases
    function: select_current_phrases
    field: current_phrases
    refresh: true
    row_args:
      extraction_phrases: extraction_phrases
      embedded_phrases: embedded_phrases
  - function: check_embed_out_of_date
    field: refresh_embed
    refresh: true
    row_args:
      extraction_phrases: extraction_phrases
      embedded_phrases: current_phrases

execute:
  - _embed

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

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
            edits and re-reads the extract and cached stores.</p>
      - type: PopulateButton
        field: _refresh_embed
        args:
          description: Refresh all
          skip_filled: false
          skip_empty: extraction_phrases
          target: embedded_phrases
          filled_key: embedding
          filled_label: embedded
          # Each flush rewrites _embed_cache.parquet (~750 MB once embedded), so a
          # small batch spends most of its time writing the cache. After the
          # prefetch, rows only look vectors up, so concurrency is cheap.
          batch: 200
          concurrency: 8
          compute: &embed_compute
            - function: llm_embed_extraction_phrases
              field: embedded_phrases
              refresh: true
              row_args:
                extraction_phrases: extraction_phrases
                model: embedding_model
                l2_normalise: l2_normalise
              column_args:
                prefetch_concern: concern_phrases
                prefetch_benefit: benefit_phrases
            - *current_phrases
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
      filled_label: embedded
      batch: 200
      concurrency: 8
      target: embedded_phrases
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

# CIP-0030 checks. on_fail: stop because 03_cluster labels clusters with an LLM.
checks:
  - name: units with phrases still to embed
    store: _data/02_embed/_embed_cache.parquet
    where: {refresh_embed: true}
    measure: rows
    max: 0
    on_fail: stop
    source: "CIP-0005: clustered phrases must match the extract"
  - name: concern phrases
    store: _data/corpus/phrases.parquet
    where: {kind: concern}
    measure: rows
    expect: 19384
    tolerance: 0.2
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Extracting concerns and benefits; Table 1 (retained phrases)"
  - name: benefit phrases
    store: _data/corpus/phrases.parquet
    where: {kind: benefit}
    measure: rows
    expect: 7815
    tolerance: 0.2
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Extracting concerns and benefits; Table 1 (retained phrases)"
  - name: phrases without embedding
    store: _data/corpus/phrases.parquet
    measure: missing
    column: embedding
    max: 0
    on_fail: stop
    source: a missing embedding means the embedding call failed for that phrase

---

# Embed phrases & explode corpus

Inherits `02_extract`, embeds concern and benefit phrases, checkpoints
`_embed_cache.parquet`, and explodes `phrases.parquet` for `03_cluster`.
