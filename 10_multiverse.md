---
layout: referia
permalink: /10_multiverse/
# =============================================================================
# Dialogue analyser — 10 multiverse (gather)
# =============================================================================
#
# CIP-0003 Stage 2. This page gathers each branch's arms (10_arms), lens
# arms (04_grain) and codebook (03_cluster) across the primary run and the
# four declared variants, matches each variant's clusters and lenses to the
# primary run's by centroid cosine, and evaluates the headline findings over
# every configuration. It never computes a branch: a branch that is missing
# or out of date makes the gather say so and withhold the verdict.
#
# It is a primary-only stage (CIP-0032): it runs once, in the primary run,
# and reads the variant branches through `_variants/*`. It inherits nothing.
#
# The three per-branch stores are read as one hstack input indexed by
# `sourceDirectory`, with the arms store leading (a left join: a branch with no
# arms has no row, and the gather reports it as missing). It relies on two
# lynguine readers: `payload_field` for a directory of list-valued YAML files
# (CIP-0036) and `parquet_directory` with column projection (CIP-0037). The
# output is the singleton `corpus` row, as in 03_cluster.
# =============================================================================

referia_config_version: 2
title: "Multiverse (gather)"
description: >
  CIP-0003 Stage 2: gather the arms of the primary run and four variant
  branches, match clusters and lenses to the primary run's, and read each
  headline finding across every configuration.
date: 2026-12-25
seq: 100

# A primary-only stage: the variant folders do not run it (CIP-0032).
variants: primary_only

display:
  layout: side_by_side

constants:
  type: yaml
  directory: _data/10_multiverse
  filename: findings.yml
  index: index
  select: pub-dialogue-v1

parameters:
  type: yaml
  directory: _data/10_multiverse
  filename: parameters.yml
  index: index
  select: pub-dialogue-v1

# One row per branch, joined on sourceDirectory (CIP-0036, CIP-0037): the arms
# (one file per branch, each a list of result rows), the lenses, and the
# codebook projected to the columns the matching reads. The first store leads the
# join, so a branch with no arms has no row and the gather reports it missing.
input:
  type: hstack
  index: sourceDirectory
  mapping: {}
  specifications:
    - type: yaml_directory
      index: sourceDirectory
      payload_field: arms
      source:
        - directory: _data/corpus
          glob: multiverse_arms.yml
        - directory: _variants
          glob: "*/_data/corpus/multiverse_arms.yml"
    - type: yaml_directory
      index: sourceDirectory
      payload_field: lens_rows
      source:
        - directory: _data/corpus
          glob: lenses.yml
        - directory: _variants
          glob: "*/_data/corpus/lenses.yml"
    - type: parquet_directory
      index: sourceDirectory
      source:
        - directory: _data/corpus
          glob: codebook.parquet
          columns: [concern_centroids, benefit_centroids, concern_labels, benefit_labels]
        - directory: _variants
          glob: "*/_data/corpus/codebook.parquet"
          columns: [concern_centroids, benefit_centroids, concern_labels, benefit_labels]

output:
  type: yaml
  filename: multiverse.yml
  directory: _data/corpus
  index: Name
  select: corpus
  strict_columns: false
  columns:
    - variant_status
    - n_variants
    - multiverse_findings
    - multiverse_matches
    - multiverse_counts
    - multiverse_complete
    - multiverse_problems
    - multiverse_summary
    - n_branches
    - n_fingerprint_results
    - n_cross_cutting_results
    - n_distance_results
    - n_temporal_results
    - multiverse_notes

viewer:
  - liquid: |
      ## Access / Assess / Address

      **Access.** `multiverse_arms.yml`, `lenses.yml` and `codebook.parquet`
      from the primary run and from each variant under `_variants/`. Nothing
      is computed here, and no branch is run from this page.

      **Assess.** Each variant's clusters and lenses are matched to the primary
      run's by centroid cosine. A match needs a cosine of at least
      `{{ match_min_cosine }}`; a cluster with no such match is _not found_,
      and is never counted as holding.

      **Address.** Each headline finding is read over every configuration it
      touches. The page reports how many hold, how many reverse and how many
      are not found, and which analysis choice moves the finding most.

  - watch:
      - variant_status
    liquid: |
      ## Variants

      {% if variant_status %}
      | Variant | Status | First changed stage |
      |---|---|---|
      {% for v in variant_status %}| {{ v.name }} | {{ v.status }} | {{ v.first_changed_stage }} |
      {% endfor %}
      {% else %}
      _Click **Gather** on the right to read the variants and gather the multiverse._
      {% endif %}

  - watch:
      - multiverse_summary
      - multiverse_complete
      - n_branches
      - n_fingerprint_results
      - n_cross_cutting_results
      - n_distance_results
      - n_temporal_results
    liquid: |
      ## Gather

      {% if multiverse_summary %}
      {% if multiverse_complete %}
      Complete: {{ n_branches }} branches; {{ n_fingerprint_results }} fingerprint,
      {{ n_cross_cutting_results }} cross-cutting, {{ n_distance_results }} distance and
      {{ n_temporal_results }} temporal results.

      ```
      {{ multiverse_summary }}
      ```
      {% else %}
      **Not a verdict.** The gather is incomplete, so no counts are given.

      ```
      {{ multiverse_summary }}
      ```

      Run or refresh the branches named above, then gather again.
      {% endif %}
      {% else %}
      _Not gathered yet._
      {% endif %}

  - watch:
      - multiverse_findings
      - multiverse_complete
    liquid: |
      ## Headline findings

      {% if multiverse_complete and multiverse_findings %}
      | Finding | Primary | Holds | Reverse | Not found | Configurations |
      |---|---|---|---|---|---|
      {% for f in multiverse_findings %}| {{ f.statement }} | {{ f.primary_text }} | {{ f.holds }} | {{ f.reverses }} | {{ f.not_found }} | {{ f.n_configurations }} |
      {% endfor %}
      {% elsif multiverse_findings %}
      _Withheld: the gather is incomplete._
      {% else %}
      _No findings yet._
      {% endif %}

execute:
  - gather_multiverse

review:
  - type: ReloadButton
    field: reload_multiverse
    args:
      description: Reload multiverse

  - type: PopulateButton
    field: gather_multiverse
    args:
      grain: corpus
      # Always recompute: the inputs belong to other branches, so a filled result
      # says nothing about whether they have changed.
      skip_filled: false
      description: Gather
      target: multiverse_findings
      compute:
        # The status of each variant first; the gather reads it as variant_status.
        - function: compute_variant_status
          field:
            - variant_status
            - n_variants
          refresh: true
          row_args:
            study_root: study_root
        - function: compute_multiverse_gather
          field:
            - multiverse_findings
            - multiverse_matches
            - multiverse_counts
            - multiverse_complete
            - multiverse_problems
            - multiverse_summary
            - n_branches
            - n_fingerprint_results
            - n_cross_cutting_results
            - n_distance_results
            - n_temporal_results
          refresh: true
          row_args:
            variant_status: variant_status
            headline_findings: headline_findings
            n_lens_runs: n_lens_runs
            sigma2_rules: sigma2_rules
            baselines: baselines
            thresholds: thresholds
            match_min_cosine: match_min_cosine
            primary_baseline: primary_baseline
            primary_threshold: primary_threshold
          column_args:
            arms_source: sourceDirectory
            arms: arms
            lenses_source: sourceDirectory
            lens_rows: lens_rows
            codebook_source: sourceDirectory
            concern_centroids: concern_centroids
            benefit_centroids: benefit_centroids
            concern_labels: concern_labels
            benefit_labels: benefit_labels

  - type: SaveButton

  - type: Section
    title: Multiverse parameters
    entries:
      - type: BoundedIntText
        field: n_lens_runs
        args:
          description: Lens runs per configuration
          min: 1
          max: 25
      - type: Text
        field: sigma2_rules
        args:
          description: Soft-assignment sigma2 rules
      - type: Text
        field: baselines
        args:
          description: Fingerprint baseline weights
      - type: Text
        field: thresholds
        args:
          description: Cross-cutting technology fractions
      - type: FloatText
        field: match_min_cosine
        args:
          description: Minimum cosine for a match

  - type: Section
    title: Multiverse notes
    entries:
      - type: Textarea
        field: multiverse_notes
        args:
          description: Multiverse notes

# CIP-0030 checks. 5 branches; 400 fingerprint, 30 cross-cutting, 10 distance and
# 10 temporal results; and no problems reported by the completeness check.
checks:
  - name: branches
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_branches
    expect: 5
    on_fail: stop
    source: "CIP-0003 Stage 2 (primary + k60, k90, prompt_b, prompt_c)"

  - name: fingerprint results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_fingerprint_results
    expect: 400
    on_fail: stop
    source: "CIP-0003 Stage 2 (5 branches x 40 arms, per kind pair)"

  - name: cross-cutting results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_cross_cutting_results
    expect: 30
    on_fail: stop
    source: "CIP-0003 Stage 2 (5 branches x 3 thresholds x 2 kinds)"

  - name: distance results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_distance_results
    expect: 10
    on_fail: stop
    source: "CIP-0003 Stage 2 (5 branches x 2 kinds)"

  - name: temporal results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_temporal_results
    expect: 10
    on_fail: stop
    source: "CIP-0003 Stage 2 (5 branches x 2 kinds)"

  - name: gather complete
    store: _data/corpus/multiverse.yml
    measure: items
    column: multiverse_problems
    expect: 0
    on_fail: stop
    source: "CIP-0003 Stage 2 (every branch present, current and the right size)"
---

# Multiverse (gather)

Gather the arms of the primary run and the four variant branches for CIP-0003.
This page reads the saved stores of each branch and never computes one.
