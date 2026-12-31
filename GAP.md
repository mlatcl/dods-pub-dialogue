# Gap map — reconstruction vs write-up grain

**Status:** Scaffold + write-up estimators in `analysis/`. Full referia
compute admission (PopulateButton → live LLM/OT runs) still needs a
working referia/lynguine/vongole environment and private PDF store.

## Not yet bit-identical

| Item | Write-up | This grain | Notes |
|------|----------|------------|-------|
| Chunk count | 10,047 | Pipeline path verified: Segment one PDF → 574 units → Save writes `_chunk_cache.yml.gz` + explode; full 66 still pending **Segment all** | Offline batch script is not the grain; use referia UI |
| Phrase counts | 19,384 / 7,815 | not yet run | Needs Extract |
| Canonical lens membership | committed mapping | Table 5 **names** in parameters; membership reconstructed by LLM runs | Do not paste prior JSON as authority without checking labels |
| Multiverse | 1,440 configs (3 prompts × k = 60, 75, 90, 105) | `enumerate_multiverse_configs` builds the grid | Gathered by `10_multiverse` once every declared branch is current |
| Human validation sample | mentioned | not specified in write-up detail | Deferred until protocol supplied |

## Assets borrowed (not code)

- `_data/02_extract/parameters.yml` prompts A/B/C — from prior study prompt text
- `_data/corpus/corpus_metadata.yml` (year, technology, data-split technology) — roster
- PDFs — **real copies** under `files/pdfs/` (symlinks escape lynguine `allowed_roots`)

## Compute names declared on stages

Stage YAML calls functions declared in `_compute/` and `vongole`:
`document_segment` (lynguine) on `01_chunk`, `llm_extract_variant` on
`02_extract` (wrapping `vongole.llm_extract_phrases` with prompt-variant
routing, explicit `max_items`, and the `C_no_decon` technology-term filter
exemption), `merge_phrase_lists`,
`select_current_phrases`, `check_embed_out_of_date`, and
`llm_embed_extraction_phrases` on `02_embed` (separating incoming
`extraction_phrases` from cached `embedded_phrases`, and exploding only
`current_phrases`), `kmeans_by_kind` and
`llm_label_clusters` on `03_cluster`, `llm_group_lenses` and
`ppca_lens_soft_weights` on `04_grain` (generating all lens runs and PPCA
softness arms into `soft_weight_arms`), `compute_shared_structure` on
`05_shared`, `compute_document_emd` on `06_distance`,
`compute_ai_fingerprint` on `07_fingerprint` (selecting `lens_run`,
`sigma2_rule`, and `baselines`), and `compute_temporal_dynamics` on
`08_temporal`. Robustness pages (`09_prompt_sensitivity`, `10_multiverse`,
`11_corpus_sensitivity`) use pure estimators in `analysis/`.

## Do not overwrite published numbers

Treat write-up tables as the published grain until a reconstruction run
is validated and GAP rows above are closed.
