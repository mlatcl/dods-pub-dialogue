---
layout: referia
permalink: /
# DODS study hub — stages in seq order. Shared stores: ./_data/corpus/
# UI template: dods-ai-dialogue/index.md (filters, sort, AAA viewer).

referia_config_version: 2
title: "UK public dialogue reports — concerns and benefits"
description: >
  Access of the pipeline map. Reconstruction of the dialogue-analyser
  write-up (shared structure, AI fingerprint, temporal stability,
  multiverse). Stages 01–11 in seq order.
date: 2026-12-17

display:
  layout: inline_list
  filter_defaults:
    _sort: seq:asc

input:
  type: markdown_directory
  index: configPath
  source:
    - directory: .
      glob: "*_*.md"
      recursive: false
      include_start_directory: true
  fields:
    - title
    - description
    - date
    - seq
    - referia_config_version
    - permalink
  store_fields:
    directory: sourceDirectory
    filename: sourceFile
    root: sourceRoot
  compute:
    - field: configPath
      function: render_liquid
      args:
        template: >-
          {% if sourceDirectory == "." %}{{ sourceFile }}{% else %}{{ sourceDirectory }}/{{ sourceFile }}{% endif %}
      row_args:
        sourceDirectory: sourceDirectory
        sourceFile: sourceFile
    - field: config_url
      function: render_liquid
      args:
        template: "{{ permalink }}"
      row_args:
        permalink: permalink
    - field: title
      function: render_liquid
      args:
        template: "{{ title }}"
      row_args:
        title: title

output:
  type: yaml
  index: configPath
  filename: _listing_scores.yml
  directory: .
  columns:
    - complete

review:
  - type: Checkbox
    field: complete
    default: false
    args:
      description: Done
  - type: SaveButton

filters:
  - field: complete
    type: boolean
    label: Complete
  - field: title
    type: contains
    label: Title

sort:
  - field: seq
    order: asc

viewer:
  - liquid: |
      ## Access / Assess / Address

      This hub is **Access** of the pipeline, not of the PDFs.

      **Access.** Data: each sibling stage page (`01_chunk.md`, …).
      Loaded as listing rows (`configPath`, `title`, `description`,
      `sourceDirectory`) via a directory glob. Open a row to enter that
      stage.

      **Assess.** None on the corpus. Each stage states its own Access /
      Assess / Address loop, including nested loops where a page both
      loads a store and answers a question.

      **Address.** None here. The write-up questions live on 05, 07, 08,
      and the robustness stages 09–11.

  - liquid: |
      Independent reconstruction of the dialogue-analyser write-up.
      Tweaks belong in each stage's `parameters.yml`. Stage UI patterns
      follow `dods-ai-dialogue` (collapsible Units / Phrases, Save,
      Store status, side_by_side for corpus-level Address stages).

      **Questions (write-up).** (1) Shared structure of concerns/benefits
      across technologies? (2) Distinctive AI fingerprint within that
      structure? (3) Stability of AI themes over time?

      Run stages in seq order. Corpus stores live in `_data/corpus/`.

      1. `01_chunk` — Access (+ Assess grain): catalog, segment, explode
      2. `02_extract` — Address extract (concern + benefit passes)
      3. `02_embed` — Address embeddings (+ Access explode and pack)
      4. `03_cluster` — Address theme cells (k-means + labels)
      5. `04_grain` — Address framing lenses + soft membership
      6. `05_shared` — Address shared structure / cross-cutting
      7. `06_distance` — Assess report EMD / MDS / PERMANOVA
      8. `07_fingerprint` — Address AI fingerprint
      9. `08_temporal` — Address temporal dynamics
      10. `09_prompt_sensitivity` — Assess prompt robustness
      11. `10_multiverse` — Address analysis-choice product
      12. `11_corpus_sensitivity` — Assess corpus / metadata robustness

      See `METHODS_MAP.md` and `GAP.md`.
---

# UK public dialogue reports

DODS reconstruction of the dialogue analyser. Open stages in seq order.
Shared stores live under `_data/corpus/`. Tweaks live in each stage’s
`parameters.yml`.
