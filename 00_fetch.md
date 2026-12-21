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
#   output        _data/corpus/corpus_metadata.yml (year, technology; what Fetch did)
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
  filename: corpus_metadata.yml
  directory: _data/corpus
  index: Name
  strict_columns: false
  columns:
    - Name
    - year
    - technology
    - technology_data_split
    - year_hint
    - filename
    - kind
    - status
    - url_used
    - bytes
    - sha256_fetched
    - hash_status
    - retrieved
    - note
    - local_file
    - fetched
    - refresh

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** `_data/corpus/sources.yml` lists the original URL of each of
      the 66 corpus files, with the sha256 of the copy the analysis ran on.
      **Fetch** saves the file under `files/` and records what happened in
      `_data/corpus/corpus_metadata.yml`, the same file that holds each
      document's `year`, `technology` and `technology_data_split`. Check those
      three against the document here; **Year per file** shows the date the
      file itself carries (PDF creation date or page publication date) so a
      wrong filename year is visible. It is a hint, not a decision: the
      `year` you set is the one the analysis uses. The `Name` stays the
      identifier whatever the year.

      **Assess.** None here beyond comparing hashes. `hash_status` is
      `identical`, `differs` (publishers re-export PDFs and edit pages, so
      `same_document` entries are expected to differ in bytes) or
      `unrecorded`.

      **Address.** None.

  - liquid: |
      ## What this page is

      Each **row is one corpus file**. **Fetch** is greyed when the file
      is already in `files/`; tick **Refresh** to re-download it. **Fetch all**
      only fetches files that are missing or marked for refresh. When the
      file is present, expand it under the row to read the PDF or page.
      Entries of kind `html` are web-published reports: the page is kept raw
      and converted to markdown. Entries of kind `html_print` are legacy
      browser prints and are reported as skipped. A failed download is
      logged, not raised.

      The same logic runs from the command line:
      `python scripts/fetch_sources.py` (add `--record` to write html hashes
      back to `sources.yml`).

localpdf:
  - directory: files
    field: local_file
    visible_if: local_file

review:
  - type: precompute
    specifications:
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
          - note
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

  - type: BoundedIntText
    field: year
    args:
      description: Year
      min: 1900
      max: 2100
  - type: Text
    field: year_hint
    args:
      description: "Year per file (recomputed; do not edit)"
  - type: Dropdown
    field: technology
    args:
      description: Technology
      options:
        - AI
        - Carbon capture
        - Drones
        - GM
        - Gene editing
        - Genetic technology
        - Geoengineering
        - Nanotechnology
        - Neuraltech
        - Nuclear
        - Quantum
  - type: Dropdown
    field: technology_data_split
    args:
      description: Technology (data split)
      options:
        - AI
        - Data
        - Carbon capture
        - Drones
        - GM
        - Gene editing
        - Genetic technology
        - Geoengineering
        - Nanotechnology
        - Neuraltech
        - Nuclear
        - Quantum

  - type: SaveButton
---

# Corpus sources — fetch PDFs and web pages

Access. Fetch the 66 corpus files from their original publishers into
`files/`, converting the seven web-published reports to markdown. Logs to
`_data/corpus/corpus_metadata.yml`, which also holds the editable year and
technology of each document.
