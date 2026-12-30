---
layout: referia
permalink: /02_extract/
# =============================================================================
# Dialogue analyser — 02 extract (concern + benefit, separate passes)
# =============================================================================
#
# Stores
# ------
#   inherit       01_chunk.md along output (chunks.yml + constants)
#   parameters    _data/02_extract/parameters.yml
#   cache         _data/02_extract/_extract_cache.parquet (Refresh checkboxes)
#   output        _data/corpus/extracts.parquet   (inherited by 02_embed)
#
# Write-up: two LLM passes (gpt-4o-mini, temp 0); 3–10 word phrases;
# tech-term filter; truncate input at 8,000 chars.
# =============================================================================

referia_config_version: 2
title: "Extract concern & benefit phrases"
description: >
  Address extract. Two separate LLM passes (concern, benefit) with
  decontextualising prompts and a deterministic tech-term filter.
date: 2026-12-21
seq: 20

inherit:
  directory: .
  filename: 01_chunk.md
  along: output
  ignore:
    - viewer
    - cache
    - filters
    - sort
    - display

display:
  layout: inline_list
  detail_fields:
    - concern_phrases
    - benefit_phrases
  list_page_size: 25
  list_paging: append
  detail_max_items: 40
  detail_text_chars: 200

# has_* are written by the extract compute; units not yet extracted match
# neither True nor False.
filters:
  - field: has_concerns
    type: boolean
    label: Has concerns
  - field: has_benefits
    type: boolean
    label: Has benefits
  - field: technology
    label: Technology
    values: [AI, Climate technologies, Data and digital technologies, Drones,
             Genetic and biotechnologies, Nanotechnology, Neuraltech, Nuclear,
             Quantum, Road transport, Science and research]
  - field: year
    label: Year
    values: [2004, 2006, 2007, 2008, 2009, 2010, 2015, 2016, 2017, 2018,
             2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]

parameters:
  type: yaml
  directory: _data/02_extract
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

# Page-local flags kept out of extracts.parquet, which 02_embed inherits.
cache:
  type: parquet
  filename: _extract_cache.parquet
  directory: _data/02_extract
  index: unit_id
  strict_columns: false
  columns:
    - refresh_concern
    - refresh_benefit

output:
  type: parquet
  filename: extracts.parquet
  directory: _data/corpus
  index: unit_id
  strict_columns: false
  select_columns:
    - unit_id
    - concern_payload
    - concern_phrases
    - benefit_payload
    - benefit_phrases
    - n_concerns
    - has_concerns
    - n_benefits
    - has_benefits
  columns:
    - concern_payload
    - concern_phrases
    - benefit_payload
    - benefit_phrases
    - n_concerns
    - has_concerns
    - n_benefits
    - has_benefits
    - extract_notes
  omit_nested_keys:
    concern_phrases:
      - embedding
    benefit_phrases:
      - embedding

viewer:
  - liquid: |
      ## Access / Assess / Address

      Nested loop on each unit: Access the chunk, Address the extract,
      Assess the tech-term filter.

      **Access.** Data: `_data/corpus/chunks.yml` (one row per unit exploded
      by `01_chunk`). Extract writes `_data/corpus/extracts.parquet` (unit
      grain: concern and benefit payloads / phrases), which `02_embed`
      inherits alongside `chunks.yml`.

      **Assess.** Deterministic word-boundary tech-term filter after
      extraction (phrases still containing technology names are dropped).

      **Address.** Concern pass and benefit pass are the content questions.
      Production prompt is A_current; B_broader and C_no_decon feed
      prompt-sensitivity and multiverse.

  - liquid: |
      ## Paper reconstruction

      Independent reconstruction of the two-pass extract. Tweaks:
      `parameters.yml`.

      > We extracted concerns and benefits from these chunks in two
      > separate LLM passes using gpt-4o-mini (temperature 0). … After
      > filtering, the pipeline retained 19,384 concern phrases … and
      > 7,815 benefit phrases.

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.n_rows }} units{% else %}absent — run 01_chunk Save.{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }} · last write {{ store_status.output.mtime }} · {{ store_status.output.size_human }} · {{ store_status.output.n_rows }} rows{% else %}absent — Extract writes _data/corpus/extracts.parquet.{% endif %}`

      ## What this page is

      Each **row is one dialogue unit** from `01_chunk`. Per-row
      **Extract concerns** / **Extract benefits** grey once that unit
      has a payload; check **Refresh concern** / **Refresh benefit** to
      run a filled unit again. Top chrome **Extract concerns all** /
      **Extract benefits all** skip filled units unless their Refresh
      box is checked; tick Refresh boxes in bulk from the listing to
      re-run many units. Expand **Concerns** / **Benefits** to read phrases.
      **Save** writes `_data/corpus/extracts.parquet`.

      LLM client diskcache is API-cost only, not this store.
      {% if store_status.llm_diskcache.exists %}
      **LLM diskcache** `{{ store_status.llm_diskcache.path }}` — {{ store_status.llm_diskcache.label }}
      {% endif %}

execute:
  - _extract_concern
  - _extract_benefit

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Extract parameters
    entries:
      - type: HTML
        args:
          value: >
            <p class="chrome-hint">These apply to every unit and are
            saved to <code>_data/02_extract/parameters.yml</code>.
            Concerns and benefits are separate passes (write-up). Runs
            send 50 units per batch, 8 calls at a time.</p>
      - type: Dropdown
        field: extract_model
        args:
          description: Extract model
          options:
            - gpt-4o-mini
            - gpt-4o
            - gpt-4.1-mini
      - type: BoundedFloatText
        field: extract_temperature
        args:
          description: Temperature
          min: 0
          max: 2
          step: 0.1
      - type: Dropdown
        field: prompt_variant
        args:
          description: Prompt variant (selects the prompts sent; edit them under Prompts)
          options:
            - A_current
            - B_broader
            - C_no_decon
      - type: BoundedIntText
        field: extraction_text_char_cap
        args:
          description: Truncate unit text at (chars)
          min: 500
          max: 16000
      - type: BoundedIntText
        field: extract_min_words
        args:
          description: Minimum words per phrase
          min: 1
          max: 20
      - type: BoundedIntText
        field: extract_max_words
        args:
          description: Maximum words per phrase
          min: 1
          max: 40
      - type: BoundedIntText
        field: max_items
        args:
          description: Maximum phrases kept per pass
          min: 1
          max: 50
      - type: Markdown
        args:
          liquid: >
            **Tech-term filter** (phrases containing any of these as a
            whole word are dropped; edit in `parameters.yml`):
            {{ tech_words | join: ", " }}

  - type: Section
    title: Prompts
    args:
      open: false
    entries:
      - type: Markdown
        args:
          liquid: >
            Active variant: **{{ prompt_variant }}**. Each variant has a
            concern and a benefit prompt; only the active pair is sent.
      - type: Textarea
        field: concern_prompt_A_current
        args:
          description: Concern prompt (A_current)
          rows: 8
      - type: Textarea
        field: benefit_prompt_A_current
        args:
          description: Benefit prompt (A_current)
          rows: 8
      - type: Textarea
        field: concern_prompt_B_broader
        args:
          description: Concern prompt (B_broader)
          rows: 8
      - type: Textarea
        field: benefit_prompt_B_broader
        args:
          description: Benefit prompt (B_broader)
          rows: 8
      - type: Textarea
        field: concern_prompt_C_no_decon
        args:
          description: Concern prompt (C_no_decon)
          rows: 8
      - type: Textarea
        field: benefit_prompt_C_no_decon
        args:
          description: Benefit prompt (C_no_decon)
          rows: 8

  - type: Section
    title: Extract store
    args:
      collapse: false
    entries:
      - type: HTML
        args:
          value: >
            <p class="chrome-hint">Per-row <strong>Extract
            concerns</strong> / <strong>Extract benefits</strong> and the
            listing <strong>… all</strong> buttons skip filled units unless
            the matching Refresh box is checked. To re-run many units,
            tick the column's Refresh boxes in the listing (bulk set),
            then use <strong>… all</strong>. <strong>Reload
            extract</strong> discards unsaved edits and re-reads
            <code>_data/corpus/extracts.parquet</code>.</p>
      - type: ReloadButton
        field: _reload
        args:
          description: Reload extract

  - type: PopulateButton
    field: _extract_concern
    args:
      description: Extract concerns
      all: true
      once: true
      refresh_if: refresh_concern
      once_blocked: Already extracted. Check Refresh concern to run again.
      batch: 50
      concurrency: 8
      target: concern_payload
      compute: &concern_compute
        function: llm_extract_variant
        field:
          - concern_payload
          - concern_phrases
          - n_concerns
          - has_concerns
        refresh: true
        row_args:
          text: text
          chunk_id: unit_id
          doc_id: doc_id
          filename: filename
          prompt_variant: prompt_variant
          prompt_A_current: concern_prompt_A_current
          prompt_B_broader: concern_prompt_B_broader
          prompt_C_no_decon: concern_prompt_C_no_decon
          model: extract_model
          temperature: extract_temperature
          min_words: extract_min_words
          max_words: extract_max_words
          max_items: max_items
          sentinel_concern: extract_sentinel_concern
          tech_words: tech_words
          char_cap: extraction_text_char_cap
        args:
          kinds:
            - concern

  - type: Checkbox
    field: refresh_concern
    args:
      description: Refresh concern

  - type: PopulateButton
    field: _extract_benefit
    args:
      description: Extract benefits
      all: true
      once: true
      refresh_if: refresh_benefit
      once_blocked: Already extracted. Check Refresh benefit to run again.
      batch: 50
      concurrency: 8
      target: benefit_payload
      compute: &benefit_compute
        function: llm_extract_variant
        field:
          - benefit_payload
          - benefit_phrases
          - n_benefits
          - has_benefits
        refresh: true
        row_args:
          text: text
          chunk_id: unit_id
          doc_id: doc_id
          filename: filename
          prompt_variant: prompt_variant
          prompt_A_current: benefit_prompt_A_current
          prompt_B_broader: benefit_prompt_B_broader
          prompt_C_no_decon: benefit_prompt_C_no_decon
          model: extract_model
          temperature: extract_temperature
          min_words: extract_min_words
          max_words: extract_max_words
          max_items: max_items
          sentinel_benefit: extract_sentinel_benefit
          tech_words: tech_words
          char_cap: extraction_text_char_cap
        args:
          kinds:
            - benefit

  - type: Checkbox
    field: refresh_benefit
    args:
      description: Refresh benefit

  - type: SaveButton

  - type: Textarea
    field: extract_notes
    args:
      description: Extract notes

# CIP-0030 checks. on_fail: stop because 02_embed pays for embeddings.
checks:
  - name: chunks with concerns
    store: _data/corpus/extracts.parquet
    where: {has_concerns: true}
    measure: rows
    expect: 6542
    tolerance: 0.2
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Extracting concerns and benefits, Table 2"
  - name: chunks with benefits
    store: _data/corpus/extracts.parquet
    where: {has_benefits: true}
    measure: rows
    expect: 2671
    tolerance: 0.2
    on_fail: stop
    source: "write-up 2026-12-17, Methods: Extracting concerns and benefits, Table 2"
  - name: chunks without concern extraction
    store: _data/corpus/extracts.parquet
    measure: missing
    column: n_concerns
    max: 0
    on_fail: stop
    source: a missing count means the concern extraction failed for that chunk
  - name: chunks without benefit extraction
    store: _data/corpus/extracts.parquet
    measure: missing
    column: n_benefits
    max: 0
    on_fail: stop
    source: a missing count means the benefit extraction failed for that chunk

---

# Extract concern & benefit phrases

Two separate LLM passes. Prompts and tech-word list live in
`_data/02_extract/parameters.yml` (taken from the prior study’s prompt
assets; pipeline logic follows the write-up).
