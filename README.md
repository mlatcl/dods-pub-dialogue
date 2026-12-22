# dods-pub-dialogue

A [DODS](https://github.com/mlatcl/dods) study: UK published public-dialogue
reports on science and technology (concerns and benefits across domains).

This repository encodes the analysis described in the dialogue-analyser
write-up (2026-12-17): 66 PDF reports, eleven technology categories,
LLM phrase extraction, embedding + k-means themes, framing lenses, then
shared-structure / AI-fingerprint / temporal / multiverse address stages.

The corpus has since grown to 71 reports (five added on 2026-12-21, supplied by
Jessica Montgomery) and a nine-category technology scheme with Data separate from
AI; the figures above describe the write-up, not the current corpus.
`_data/corpus/corpus_metadata.yml` is the current roster.

## What is public, what is not

This repo holds the analysis: configs, prompts, parameters, methods map,
and placeholder catalog shape.

PDFs, converted HTML/markdown, derived stores with phrase text, embeddings,
and LLM caches stay local. Copy `local.example.yml` to `local.yml`.
`00_fetch` reads `_data/corpus/sources.yml` (`input`) and writes fetch state
and reviewed metadata (`year`, `technology`, `technology_data_split`) to
`_data/corpus/corpus_metadata.yml` (`output`). `01_chunk` inherits `00_fetch`
directly and writes segmented units to `_data/corpus/chunks.yml` (`pack`).
Put PDFs under `files/pdfs/` (and fetched HTML/markdown under `files/html/`)
as **real files** (symlinks resolve outside lynguine `allowed_roots` and fail
Segment).

Do not commit `local.yml`, filled corpus stores under `_data/corpus/`
except the tracked templates, or PDF binaries under `files/pdfs/`.

## Stages

Run in directory order. Shared stores live in `_data/corpus/`.

0. `00_fetch` — download the corpus from its original publishers into `files/` (access only; also `scripts/fetch_sources.py`)
1. `01_chunk` — catalog PDFs and web pages and segment with lynguine `pub_dialogue.v1`
2. `02_extract` — concern and benefit phrases (gpt-4o-mini, temp 0)
3. `02_embed` — embed phrases (`text-embedding-3-large`) and L2-normalise
4. `03_cluster` — k-means (k=75; seed 42; 10 inits) + cluster labels
5. `04_grain` — lens grouping (8–12), five runs, PPCA soft membership
6. `05_shared` — technology-equalised coverage / cross-cutting themes
7. `06_distance` — report EMD (cosine ground on centroids), MDS, PERMANOVA
8. `07_fingerprint` — AI vs non-AI cluster and lens gaps
9. `08_temporal` — AI windows, normalised entropy, temporal PERMANOVA
10. `09_prompt_sensitivity` — A/B/C prompt agreement on a stratified sample
11. `10_multiverse` — 600 analysis-choice configurations
12. `11_corpus_sensitivity` — phrase floors, prominence thresholds, Data split

Read `METHODS_MAP.md` for write-up ↔ stage mapping. Read `GAP.md` before
treating any grain as published numbers.

## Data layout

- `_data/corpus/` — shared stores: documents, chunks, extracts, phrases,
  codebook, Part outputs, constants, tech metadata
- `_data/01_chunk/`, `_data/02_extract/`, … — per-stage `parameters.yml`,
  caches, intermediates
- `files/pdfs/` — PDF reports (gitignored)

## Install and run

```bash
./install_and_run.sh --local --install-only   # editable referia from ~/lawrennd/referia
./install_and_run.sh --port 8001              # serve this review root
```

## Related

- Approach: [mlatcl/dods](https://github.com/mlatcl/dods)
- Sibling study: [mlatcl/dods-ai-dialogue](https://github.com/mlatcl/dods-ai-dialogue)
- Tool: [lawrennd/referia](https://github.com/lawrennd/referia) / lynguine
