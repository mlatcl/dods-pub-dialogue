---
layout: referia
permalink: /00_fetch/
# =============================================================================
# Dialogue analyser — 00 fetch the corpus from its original sources
# =============================================================================
#
# Stores
# ------
#   parameters    _data/00_fetch/parameters.yml
#   input         _data/corpus/sources.yml        (one row per corpus file)
#   output        _data/corpus/fetch_log.yml      (what Fetch did, per file)
#
# Access only (Fynesse): fetches bytes and records provenance. No cleaning,
# filtering or interpretation. PDFs are saved to files/pdfs/; web pages
# (kind: html, CIP-0001) are saved raw to files/html/<Name>.html and converted
# to files/html/<Name>.md, which 01_chunk reads. The logic is
# analysis/source_fetch.py, shared with scripts/fetch_sources.py.
# =============================================================================

referia_config_version: 2
title: "Corpus sources — fetch PDFs and web pages"
description: >
  Access. Download each corpus file from its original publisher (Internet
  Archive raw copy as fallback), convert web-published reports to markdown,
  and log the URL used, bytes, sha256 and match against the analysed copy.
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

output:
  type: yaml
  filename: fetch_log.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - Name
    - filename
    - kind
    - status
    - url_used
    - bytes
    - sha256_fetched
    - hash_status
    - retrieved
    - note

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** `_data/corpus/sources.yml` lists the original URL of each of
      the 66 corpus files, with the sha256 of the copy the analysis ran on.
      **Fetch** saves the file under `files/` and records what happened in
      `_data/corpus/fetch_log.yml`.

      **Assess.** None here beyond comparing hashes. `hash_status` is
      `identical`, `differs` (publishers re-export PDFs and edit pages, so
      `same_document` entries are expected to differ in bytes) or
      `unrecorded`.

      **Address.** None.

  - liquid: |
      ## What this page is

      Each **row is one corpus file**. **Fetch** downloads it if missing and
      never overwrites unless `force: true` in `_data/00_fetch/parameters.yml`.
      Entries of kind `html` are web-published reports: the page is kept raw
      and converted to markdown. Entries of kind `html_print` are legacy
      browser prints and are reported as skipped. A failed download is
      logged, not raised.

      The same logic runs from the command line:
      `python scripts/fetch_sources.py` (add `--record` to write html hashes
      back to `sources.yml`).

review:
  - type: PopulateButton
    field: _fetch
    args:
      description: Fetch
      target: status
      compute:
        function: fetch_source
        field:
          - status
          - url_used
          - bytes
          - sha256_fetched
          - hash_status
          - retrieved
          - note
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
          force: force

  - type: SaveButton
---

# Corpus sources — fetch PDFs and web pages

Access. Fetch the 66 corpus files from their original publishers into
`files/`, converting the seven web-published reports to markdown. Logs to
`_data/corpus/fetch_log.yml`.
