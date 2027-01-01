---
layout: referia
permalink: /10_multiverse/
# =============================================================================
# Dialogue analyser — 10 multiverse (gather)
# =============================================================================
#
# CIP-0003 Stage 2, CIP-0004. This page gathers each branch's arms
# (10_arms), lens arms (04_grain) and codebook (03_cluster) across the
# primary run and the declared prompt-by-k variants, matches each variant's
# clusters and lenses to the primary run's by centroid cosine, and evaluates
# the headline findings over every configuration. It never computes a
# branch: a branch that is missing or out of date makes the gather say so
# and withhold the verdict.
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
  CIP-0003 Stage 2: gather the arms of the primary run and the declared
  prompt-by-k variant branches, match clusters and lenses to the primary
  run's, and read each headline finding across every configuration.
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
    - multiverse_primary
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

      **Assess.** Each variant's clusters and lenses are matched one-to-one to
      the primary run's by the cosine of their centred centroids. A match needs a
      cosine of at least {% if match_min_cosine %}`{{ match_min_cosine }}`{% else %}`match_min_cosine`, which is **not set yet**{% endif %};
      a cluster or lens with no match is _not found_, and is never counted as
      holding.

      **Address.** Each headline finding is read over every configuration it
      touches. The page reports how many hold, how many reverse and how many
      are not found, and which analysis choice moves the finding most. A
      fingerprint finding is read in its own AI comparison: all other domains
      unless `findings.yml` names another.

  - watch:
      - variant_status
    liquid: |
      ## Variants at the last gather

      {% if variant_status %}
      Each variant's status when **Gather** was last run. It may have changed
      since: the [variants page](/variants) shows the status now.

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
    # A stored true or false loads as a numpy bool. Liquid counts numpy's False as
    # true, and neither equals `true`, so the value is compared as text.
    liquid: |
      ## Gather

      {% assign complete = multiverse_complete | append: "" | downcase %}
      {% if multiverse_summary %}
      {% if complete == "true" %}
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

      Settle the findings and the cut-off first (see "Primary run"), then run or
      refresh the branches named above, and gather again.
      {% endif %}
      {% else %}
      _Not gathered yet._
      {% endif %}

  - watch:
      - multiverse_primary
    liquid: |
      ## Primary run

      {% if multiverse_primary.findings %}
      Read when **Gather** was last run, so a later primary run is not shown.
      It uses the primary run only, so this can be used before any variant
      result is seen. A finding with a problem must be restated in
      `findings.yml` and in CIP-0005.

      | Finding | Recorded | At the last gather | Problem |
      |---|---|---|---|
      {% for f in multiverse_primary.findings %}| {{ f.statement }} | {{ f.recorded }} | {% if f.value == nil %}—{% else %}{{ f.value | round: 4 }}{% endif %} | {{ f.problem }} |
      {% endfor %}

      ### Lens gaps

      | Kind | Lens | Gap (pp) |
      |---|---|---|
      {% for g in multiverse_primary.lens_gaps.concern %}| concern | {{ g.lens }} | {{ g.gap | round: 2 }} |
      {% endfor %}{% for g in multiverse_primary.lens_gaps.benefit %}| benefit | {{ g.lens }} | {{ g.gap | round: 2 }} |
      {% endfor %}

      ### Largest cluster gaps

      | Kind | Cluster | Gap (pp) |
      |---|---|---|
      {% for g in multiverse_primary.largest_cluster_gaps.concern %}| concern | {{ g.cluster }} | {{ g.gap | round: 2 }} |
      {% endfor %}{% for g in multiverse_primary.largest_cluster_gaps.benefit %}| benefit | {{ g.cluster }} | {{ g.gap | round: 2 }} |
      {% endfor %}

      ### Choosing the cut-off

      The primary run's free lens runs, matched one-to-one to run 0 with no
      cut-off. Set `match_min_cosine` between the matched pairs and the others.

      | Kind | Pairs | Lowest | 5% | Median | 95% | Highest |
      |---|---|---|---|---|---|---|
      {% assign m = multiverse_primary.matching.concern.matched %}| concern | matched ({{ m.n }}) | {{ m.min | round: 3 }} | {{ m.p5 | round: 3 }} | {{ m.median | round: 3 }} | {{ m.p95 | round: 3 }} | {{ m.max | round: 3 }} |
      {% assign m = multiverse_primary.matching.concern.others %}| concern | others ({{ m.n }}) | {{ m.min | round: 3 }} | {{ m.p5 | round: 3 }} | {{ m.median | round: 3 }} | {{ m.p95 | round: 3 }} | {{ m.max | round: 3 }} |
      {% assign m = multiverse_primary.matching.benefit.matched %}| benefit | matched ({{ m.n }}) | {{ m.min | round: 3 }} | {{ m.p5 | round: 3 }} | {{ m.median | round: 3 }} | {{ m.p95 | round: 3 }} | {{ m.max | round: 3 }} |
      {% assign m = multiverse_primary.matching.benefit.others %}| benefit | others ({{ m.n }}) | {{ m.min | round: 3 }} | {{ m.p5 | round: 3 }} | {{ m.median | round: 3 }} | {{ m.p95 | round: 3 }} | {{ m.max | round: 3 }} |
      {% else %}
      _Run and save the primary run to `/10_arms/`, then click **Gather**._
      {% endif %}

  - watch:
      - multiverse_findings
      - multiverse_complete
    liquid: |
      ## Headline findings

      {% assign complete = multiverse_complete | append: "" | downcase %}
      {% if complete == "true" %}
      | Finding | Primary | Holds | Reverse | Not found | Configurations |
      |---|---|---|---|---|---|
      {% for f in multiverse_findings %}| {{ f.statement }} | {{ f.primary_text }} | {{ f.holds }} | {{ f.reverses }} | {{ f.not_found }} | {{ f.n_configurations }} |
      {% endfor %}
      {% else %}
      _Withheld until the gather is complete._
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
            - multiverse_primary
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
            comparisons: comparisons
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
      - type: Text
        field: comparisons
        args:
          description: AI comparisons (07_fingerprint)
      - type: FloatText
        field: match_min_cosine
        args:
          description: Minimum cosine for a match (centred)

  - type: Section
    title: Multiverse notes
    entries:
      - type: Textarea
        field: multiverse_notes
        args:
          description: Multiverse notes

# CIP-0030 checks. The declared grid is 12 branches (k = 60, 75, 90, 105
# on prompts A, B and C); 2,400 fingerprint, 72 cross-cutting, 24 distance
# and 24 temporal results; and no problems reported by the completeness
# check. CIP-0004 omitted k = 120 after the k = 105 size tables failed
# the stop rule.
checks:
  - name: branches
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_branches
    expect: 12
    on_fail: stop
    source: "CIP-0004 (primary plus the eleven declared variants)"

  - name: fingerprint results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_fingerprint_results
    expect: 2400
    on_fail: stop
    source: "CIP-0005, section 5 (12 branches x 100 results x 2 kinds)"

  - name: cross-cutting results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_cross_cutting_results
    expect: 72
    on_fail: stop
    source: "CIP-0004 (12 branches x 3 thresholds x 2 kinds)"

  - name: distance results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_distance_results
    expect: 24
    on_fail: stop
    source: "CIP-0004 (12 branches x 2 kinds)"

  - name: temporal results
    store: _data/corpus/multiverse.yml
    measure: value
    column: n_temporal_results
    expect: 24
    on_fail: stop
    source: "CIP-0004 (12 branches x 2 kinds)"

  - name: gather complete
    store: _data/corpus/multiverse.yml
    measure: items
    column: multiverse_problems
    expect: 0
    on_fail: stop
    source: "CIP-0003 Stage 2 (every branch present, current and the right size)"
---

# Multiverse (gather)

Gather the arms of the primary run and the declared prompt-by-k variant
branches. This page reads the saved stores of each branch and never
computes one.
