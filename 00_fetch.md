---
layout: referia
permalink: /00_fetch/
# =============================================================================
# Dialogue analyser — 00 fetch the corpus from its original sources
# =============================================================================
#
# Stores
# ------
#   constants     _data/corpus/constants.yml
#   parameters    _data/00_fetch/parameters.yml
#   input         _data/corpus/sources.yml          (read-only source URLs, reference hashes, year and technology)
#   output        _data/corpus/corpus_metadata.yml  (year/technology copied from sources.yml + fetch state; inherited by 01_chunk)
#
# Access only (Fynesse): fetches bytes and records provenance in the output
# store. Never writes back to sources.yml. PDFs are saved to files/pdfs/; web
# pages (kind: html, CIP-0001) are saved raw to files/html/<Name>.html and
# converted to files/html/<Name>.md, which 01_chunk reads via inherit.
# =============================================================================

referia_config_version: 2
title: "Corpus sources — fetch PDFs and web pages"
description: >
  Access. Download each corpus file from its original publisher (Internet
  Archive raw copy as fallback), convert web-published reports to markdown,
  copy each report's year and technology label from sources.yml, and write
  fetch provenance to _data/corpus/corpus_metadata.yml.
date: 2026-12-21
seq: 5

display:
  layout: inline_list
  list_page_size: 20
  list_paging: append

constants:
  type: yaml
  directory: _data/corpus
  filename: constants.yml
  index: index
  select: pub-dialogue-v1

parameters:
  type: yaml
  directory: _data/00_fetch
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: yaml
  filename: sources.yml
  directory: _data/corpus
  index: Name
  mapping: {}

output:
  type: yaml
  filename: corpus_metadata.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - doc_id
    - year
    - technology
    - year_hint
    - status
    - url_used
    - bytes
    - sha256_fetched
    - hash_status
    - retrieved
    - fetch_note
    - local_file
    - fetched
    - refresh
    - fetch_notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** `_data/corpus/sources.yml` is the read-only input store of
      corpus URLs, reference hashes, and each report's year and technology
      label (`seed_year`, `seed_technology`). It is the only place a year or
      label is edited: this page copies both on every load. **Fetch** downloads
      the file under `files/` and **Save** writes only output fields — `year`,
      `technology`, and fetch provenance — to
      `_data/corpus/corpus_metadata.yml`, which `01_chunk` inherits together
      with `sources.yml`. **Year per file** (`year_hint`) shows the date the
      file itself carries (PDF creation date or page publication date) so a
      wrong filename year is visible.

      **Assess.** None here beyond comparing hashes. `hash_status` is
      `identical`, `differs` (publishers re-export PDFs and edit pages, so
      `same_document` entries are expected to differ in bytes) or
      `unrecorded`.

      **Address.** None.

  - liquid: |
      ## Source: `{{ Name }}`

      - **Title:** {{ title }} ({{ publisher }})
      - **Year / technology:** {{ year }} / {{ technology }} (edit in `sources.yml`)
      - **Input file / kind:** `{{ filename }}` (`{{ kind }}`) — [source URL]({{ source_url }})
      - **Fetch status:** `{{ status | default: "not run in this session" }}` · local copy: `{{ local_file | default: "missing" }}` · hash match: `{{ hash_status | default: "—" }}`{% if fetch_note %} ({{ fetch_note }}){% endif %}

      The same logic runs from the command line:
      `python scripts/fetch_sources.py` (pass `--save` to write fetch state to
      `_data/corpus/corpus_metadata.yml`; `sources.yml` is never modified).

localpdf:
  - directory: files
    field: local_file
    visible_if: local_file

review:
  - type: precompute
    specifications:
      - function: seed_corpus_metadata
        field:
          - year
          - technology
          - doc_id
        refresh: true
        row_args:
          name: Name
          seed_year: seed_year
          seed_technology: seed_technology
          doc_id: doc_id
      - function: source_presence
        field:
          - local_file
          - fetched
          - year_hint
        refresh: true
        row_args:
          filename: filename
          kind: kind
          root: root
          refresh: refresh

  - type: PopulateButton
    field: _fetch
    args:
      description: Fetch
      target: fetched
      once: true
      once_blocked: Already in files/; tick Refresh to re-download.
      refresh_if: refresh
      batch: 5
      compute:
        function: fetch_source
        field:
          - status
          - url_used
          - bytes
          - sha256_fetched
          - hash_status
          - retrieved
          - fetch_note
          - local_file
          - fetched
          - year_hint
          - refresh
        refresh: true
        row_args:
          filename: filename
          source_url: source_url
          kind: kind
          html_scope: html_scope
          sha256: sha256
          sha256_html: sha256_html
          verification: verification
          root: root
          refresh: refresh

  - type: Checkbox
    field: refresh
    args:
      description: Refresh (re-download although present)

  - type: Text
    field: year_hint
    args:
      description: "Year per file (recomputed; do not edit)"
  - type: Textarea
    field: fetch_notes
    args:
      description: Fetch notes
      rows: 2

  - type: SaveButton
---

# Corpus sources — fetch PDFs and web pages

Access. Fetch the 73 corpus files from their original publishers into
`files/`, converting the web-published reports to markdown. Static URLs,
reference hashes, `year` and `technology` are read from
`_data/corpus/sources.yml`; the last two are copied, with the fetch state, to
`_data/corpus/corpus_metadata.yml` and inherited by `01_chunk`.
