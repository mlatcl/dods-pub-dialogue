---
layout: referia
permalink: /04_grain/
# UI template: 05_shared.md (side_by_side, Store status, Save).
# Read-only view over the outputs of scripts/run_cluster_lenses.py; the
# grouping and PPCA steps get buttons once vongole CIP-000A admits the
# _compute candidates on restricted servers.
referia_config_version: 2
title: "Grain: framing lenses and PPCA soft membership"
description: >
  LLM grouping of the 75 concern and 75 benefit clusters into framing
  lenses, stability over five free runs, and per-lens PPCA soft weights
  under the four σ² rules.
date: 2026-12-20
seq: 40

display:
  layout: side_by_side

parameters:
  type: yaml
  directory: _data/04_grain
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

input:
  type: yaml
  filename: lens_view.yml
  directory: _data/corpus
  index: kind

output:
  type: yaml
  filename: grain_notes.yml
  directory: _data/04_grain
  index: kind
  strict_columns: false

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** Cluster labels and centroids from `03_cluster`
      (`clusters.parquet`).

      **Assess.** None at this stage: grouping clusters into lenses is
      already question-shaped, because the lens prompt names what we look for.

      **Address.** Framing lenses for concerns and benefits, their stability
      across LLM runs, and soft cluster→lens weights that 05–08 aggregate.

  - liquid: |
      ## Paper reconstruction

      An LLM groups the 75 cluster labels of each kind into 8–12 framing
      lenses, with a repair pass so every cluster has a lens. Five free runs
      measure stability as co-membership agreement (Jaccard over cluster
      pairs). The headline grouping follows write-up Table 5: 10 concern and
      11 benefit lenses.

      Each lens gets a closed-form PPCA fit on its member-cluster centroids;
      a cluster's soft weight over lenses is the normalised PPCA likelihood
      at a shared σ². σ² comes from a stability curve over a log grid:
      **constrained** is the minimum mean EMD between runs whose effective
      support lies within 0.2–0.6 × the lens count (shaded band), **harder** and
      **softer** are one grid step either side, and **hard** is the
      smallest σ².

  - liquid: |
      ## {{ kind | capitalize }} lenses{% if stub_llm %} — STUB (offline LLM stand-in){% endif %}

      {{ n_headline_lenses }} headline lenses over {{ n_clusters }} clusters
      ({{ n_phrases }} phrases, model `{{ model }}`, seed {{ seed }}).

      | Lens | Clusters | Phrases | Strongest soft members (constrained σ²) |
      |---|---|---|---|
      {% for l in headline_lenses %}| **{{ l.lens }}** | {{ l.n_clusters }} | {{ l.n_phrases }} | {{ l.soft_top }} |
      {% endfor %}

  - liquid: |
      ## Stability and σ²

      {{ n_lens_runs }} free runs with lens counts {{ run_lens_counts | join: ", " }};
      mean co-membership Jaccard **{{ mean_jaccard | round: 3 }}**.

      | Rule | σ² | Effective support |
      |---|---|---|
      {% for r in sigma2_rules %}| {{ r.rule }} | {{ r.sigma2_label }} | {{ r.eff_support | round: 2 }} |
      {% endfor %}

  - type: PlotlyFigure
    field: sigma2_spec
    size:
      mode: container
      observe: true
      aspect_ratio: 4/3

  - liquid: |
      ## Lens membership

      {% for l in headline_lenses %}**{{ l.lens }}** — {{ l.members }}

      {% endfor %}

  - liquid: |
      ## Store status

      **Input** `{% if store_status.input.exists %}{{ store_status.input.path }} · {{ store_status.input.mtime }}{% else %}absent — run scripts/run_cluster_lenses.py{% endif %}`

      **Output** `{% if store_status.output.exists %}{{ store_status.output.path }}{% else %}absent — Save writes grain_notes.yml{% endif %}`

      ## How these outputs are produced

      This page only displays results. Run, from the repository root:

      ```
      .venv/bin/python scripts/run_cluster_lenses.py              # live, needs OPENAI_API_KEY
      .venv/bin/python scripts/run_cluster_lenses.py --stub-llm   # offline, writes _data/corpus/stub/
      .venv/bin/python scripts/run_cluster_lenses.py --view-only  # rebuild lens_view.yml only
      ```

      The run writes `clusters.parquet`, `cluster_assignments.parquet`,
      `lenses.yml`, `lens_soft_weights.parquet` and `lens_view.yml` in
      `_data/corpus/`. Headline lens names come from
      `_data/04_grain/parameters.yml`. Buttons that run these steps from the
      page will follow once vongole CIP-000A lets restricted servers admit
      the `_compute` candidates.

review:
  - type: precompute
    specifications:
      - function: named_store_status
        field: store_status
        refresh: true

  - type: Section
    title: Lens review
    entries:
      - type: ReloadButton
        field: _reload
        args:
          description: Reload lenses
      - type: SaveButton
      - type: Textarea
        field: notes
        args:
          description: Notes on these lenses
---

# Grain: framing lenses and PPCA soft membership

Groups clusters into the write-up's framing lenses and records how firmly
each cluster belongs to each lens. One row per kind: concern, then benefit.
