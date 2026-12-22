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
| Multiverse | 600 configs | `enumerate_multiverse_configs` builds the grid | Running the product is deferred |
| Human validation sample | mentioned | not specified in write-up detail | Deferred until protocol supplied |

## Assets borrowed (not code)

- `_data/02_extract/parameters.yml` prompts A/B/C — from prior study prompt text
- `_data/corpus/corpus_metadata.yml` (year, technology, data-split technology) — roster
- PDFs — **real copies** under `files/pdfs/` (symlinks escape lynguine `allowed_roots`)

## Compute names declared on stages

Stage YAML calls functions such as `document_segment` (lynguine),
`llm_extract_phrases`, `embed_and_pack_phrases`, `fit_kmeans_and_label`,
`group_lenses_and_soft_weights`, `compute_shared_structure`,
`compute_document_emd`, `compute_ai_fingerprint`,
`compute_temporal_dynamics`, `run_prompt_sensitivity`, `run_multiverse`,
`run_corpus_sensitivity`. Pure estimators used by those flows live under
`analysis/`. Restricted YAML admission must follow the referia/vongole
policy before Populate buttons succeed in a live server.

## Do not overwrite published numbers

Treat write-up tables as the published grain until a reconstruction run
is validated and GAP rows above are closed.
