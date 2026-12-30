# dods-pub-dialogue

A [DODS](https://github.com/mlatcl/dods) study: UK published public-dialogue
reports on science and technology (concerns and benefits across domains).

This repository runs the analysis: PDF reports, technology categories,
LLM phrase extraction, embedding + k-means themes, framing lenses, then
shared-structure / AI-fingerprint / temporal / multiverse address stages.

The current roster is 73 reports, listed with their labels in
`_data/corpus/sources.yml` (CIP-0005).
The primary analysis settings are **prompt A** (`prompt_variant: A_current`)
and **k = 75** (`n_vq: 75`). The figures a rerun should recover are those
of the temperature-0 primary run of 2026-12-25, recorded below. That run
used the earlier 71 reports and labels, and has not yet been repeated on
the current roster.

Headline findings and the multiverse matching rule live in
`_data/10_multiverse/findings.yml` and CIP-0003. Stage-level numbers from
that same run are in `METHODS_MAP.md` under "Primary run, temperature 0,
2026-12-25".

## What is public, what is not

This repo holds the analysis: configs, prompts, parameters, methods map,
and placeholder catalog shape.

PDFs, converted HTML/markdown, derived stores with phrase text, embeddings,
and LLM caches stay local. Copy `local.example.yml` to `local.yml`.
`00_fetch` reads `_data/corpus/sources.yml` (`input`) and writes fetch state
and a copy of each report's `year` and `technology` to
`_data/corpus/corpus_metadata.yml` (`output`). `01_chunk` inherits `00_fetch`
directly and writes segmented units to `_data/corpus/chunks.yml` (`pack`).
Put PDFs under `files/pdfs/` (and fetched HTML/markdown under `files/html/`)
as **real files** (symlinks resolve outside lynguine `allowed_roots` and fail
Segment).

### Technology labels

Each report has one label. A label or year is edited only in `sources.yml`
(`seed_technology`, `seed_year`); `00_fetch` copies both on every load.
Reports are classified by these principles:

- A report is classified by the substantive focus of the engagement: its
  stated objectives and the questions put to participants. The concerns and
  benefits found in it play no part.
- **AI:** the primary focus is artificial intelligence, machine learning or
  automated decision-making, including applications, implications and
  governance.
- **Data and digital technologies:** the primary focus is the collection,
  analysis, sharing, use or governance of data, wider digital technologies,
  or their relationship with society. This includes engagements whose primary
  focus is biometrics or digital identity, and engagements that consider AI
  alongside other digital technologies. An engagement that only touches on
  biometrics or digital identity is classified by its own primary focus.
- **Science and research:** the primary focus is science or research in
  general, not a technology. These reports help to build the shared themes
  but are left out of technology comparisons
  (`comparison_excluded_technologies` in `_data/05_shared/parameters.yml`).
- An engagement covering several technologies is classified by its
  overarching subject.
- Waves of a longitudinal study share a label unless the research remit
  changes.
- Domains are broad, grouping related techniques and applications at a
  comparable level.
- Classification is at report level, and reflects the material analysed
  rather than the wider programme it came from.
- The corpus holds primary reports of public attitudes research and
  engagement. Evidence reviews, syntheses, and evaluations of engagements
  already in the corpus are excluded.

Labels are reviewed in a spreadsheet with the columns filename, technology
and year. Export one from `sources.yml`, or check one against it. The check
must pass before a primary run:

```bash
.venv/bin/python scripts/check_metadata_sheet.py export review.xlsx
```

```bash
.venv/bin/python scripts/check_metadata_sheet.py check review.xlsx
```

### Changing a report or its file

`01_chunk` records the hash of the file each unit came from. A run segments
a report again when its file changes, and stops if any unit is left from
another file. Extracts are kept per unit, and a unit's identifier is only its
position in the file, so units whose text has changed must also be removed
from the later stores. Take a snapshot, then see what would go:

```bash
.venv/bin/python scripts/clear_superseded_units.py
```

`--rename OLD=NEW` keeps the extracts of a renamed report. Nothing changes
without `--apply`. Afterwards run `01_chunk` to `02_embed` **without**
`--refresh`, so that only the missing units are extracted and embedded, and
then the later stages with `--refresh`.

Do not commit `local.yml`, filled corpus stores under `_data/corpus/`
except the tracked templates, or PDF binaries under `files/pdfs/`.

## Stages

Run in `seq` order. Shared stores live in `_data/corpus/`. The primary
run is prompt A at temperature 0, k = 75, from `01_chunk` through
`10_arms`. `10_multiverse` gathers that primary branch with the declared
prompt-by-k variants and belongs after those variants have finished.

0. `00_fetch` — download the corpus from its original publishers into `files/` (access only; also `scripts/fetch_sources.py`)
1. `01_chunk` — catalog PDFs and web pages and segment with lynguine `pub_dialogue.v1`
2. `02_extract` — concern and benefit phrases (gpt-4o-mini, temperature 0, prompt A)
3. `02_embed` — embed phrases (`text-embedding-3-large`) and L2-normalise
4. `03_cluster` — k-means (k=75; seed 42; 10 inits) + cluster labels
5. `04_grain` — lens grouping (8–12), five runs, PPCA soft membership
6. `05_shared` — technology-equalised coverage / cross-cutting themes
7. `06_distance` — report EMD (cosine ground on centroids), MDS, PERMANOVA
8. `07_fingerprint` — AI vs non-AI cluster and lens gaps
9. `08_temporal` — AI windows, normalised entropy, temporal PERMANOVA
10. `09_prompt_sensitivity` — A/B/C prompt agreement on a stratified sample (primary only)
11. `10_arms` — cheap analysis choices inside this branch (primary and each variant)
12. `10_multiverse` — gather the twelve branches and test the headline findings (primary only)
13. `11_corpus_sensitivity` — phrase floors, prominence thresholds, thin technologies (primary only)

## Data layout

- `_data/corpus/` — shared stores: documents, chunks, extracts, phrases,
  codebook, Part outputs, constants, tech metadata
- `_data/01_chunk/`, `_data/02_extract/`, … — per-stage `parameters.yml`,
  caches, intermediates
- `files/pdfs/` — PDF reports (gitignored)
- `_variants/` — k60, k90, k105, prompt_b, prompt_b_k60, prompt_b_k90,
  prompt_b_k105, prompt_c, prompt_c_k60, prompt_c_k90, prompt_c_k105
  (gitignored; built from `_data/10_multiverse/variants.yml`)
- `_runs/` — CLI run records (gitignored)

## Install

Referia needs Python 3.11, 3.12 or 3.13. GitHub lynguine `main` pins
pandas 2, which has wheels for those versions. When `python3` is newer,
the install script uses `python3.13` if it is on `PATH`. From the study
root:

```bash
./install_and_run.sh --install-only
source .venv/bin/activate
referia check --root .
```

The script installs referia, lynguine and vongole from GitHub `main`.
Those commits implement the readers and run controls this study uses.
A second run of the same command fetches current `main` and reinstalls
the three packages. If `.venv` was created with Python 3.14 or 3.15,
recreate it with `./install_and_run.sh --reinstall --install-only`.
`--local` instead installs editable checkouts from `~/lawrennd/referia`,
`~/lawrennd/lynguine` and `~/lawrennd/vongole`. Use the study `.venv`.
The compute names this study calls live under `_compute/`, so every
`run` and `serve` needs `--compute-profile development` and
`--candidate-path _compute`.

Put the OpenAI key in a gitignored `.env` at the study root:

```
OPENAI_API_KEY=sk-...
```

Referia reads `OPENAI_API_KEY` from the environment after loading `.env`.
Extract, embed, cluster labels and lens grouping all call OpenAI.

Confirm the primary parameters before a rerun:

| File | Setting | Primary value |
|------|---------|---------------|
| `_data/02_extract/parameters.yml` | `prompt_variant` | `A_current` |
| `_data/02_extract/parameters.yml` | `extract_temperature` | `0` |
| `_data/02_extract/parameters.yml` | `extraction_text_char_cap` | `8000` |
| `_data/03_cluster/parameters.yml` | `n_vq` | `75` |
| `_data/03_cluster/parameters.yml` | `seed` | `42` |
| `_data/04_grain/parameters.yml` | `lens_temperature` | `0.7` |

If `files/pdfs/` and `files/html/` already hold the 73 sources, start at
`01_chunk`. Otherwise run `00_fetch` first.

Set both PopulateButtons on `02_embed` to `batch: 200` and
`concurrency: 8`. Each embed flush rewrites `_embed_cache.parquet`
(about 750 MB once the corpus is embedded), so a small batch spends most
of its time writing the cache.

`_config.yml` sets `referia.urls: permalink`. Exclude `_snapshots`,
`_runs` and `_backup` there so `referia serve --root .` can scan the
stage pages. Snapshot copies otherwise repeat permalinks such as
`/01_chunk/`.

## Run the primary pipeline (prompt A, k = 75)

The primary run writes the stores the variants share: chunks, prompt A
extracts, embeddings, the k = 75 codebook, lenses, and
`multiverse_arms.yml`. `overnight.zsh` is that command.

Dry-run first. The plan should start at `01_chunk` and stop at `10_arms`:

```bash
cd ~/mlatcl/dods-pub-dialogue
.venv/bin/referia run --root . --from 01_chunk --to 10_arms --refresh \
  --compute-profile development --candidate-path _compute \
  --dry-run --yes --verbose
```

Then run. `--refresh` recomputes rows that already have output, including
every paid extract and embedding. Five
stage checks still expect an earlier grain (10,047 chunks; 2,671 chunks
with benefits; 19,384 / 7,815 concern / benefit phrases; 27,199
clustered phrases). Prompt A with an 8,000-character cap on the
12,172-unit corpus produces the counts in the results section, so those
checks fail on a successful primary run. Pass `--accept` for each
failing check. The quoted strings are the reasons recorded in the run
log:

```bash
cd ~/mlatcl/dods-pub-dialogue
./overnight.zsh
```

The same command without the wrapper:

```bash
cd ~/mlatcl/dods-pub-dialogue
.venv/bin/referia run --root . --from 01_chunk --to 10_arms --refresh \
  --compute-profile development --candidate-path _compute \
  --yes --verbose \
  --accept "chunks: current corpus yields 12,172 units; the check still expects 10,047" \
  --accept "chunks with concerns: check still expects 6,542" \
  --accept "chunks with benefits: current extract yields more than the check's expect of 2,671" \
  --accept "concern phrases: current extract yields more than the check's expect of 19,384" \
  --accept "benefit phrases: current extract yields more than the check's expect of 7,815" \
  --accept "clustered phrases: current codebook yields more than the check's expect of 27,199"
```

A finished primary run leaves these stores current:

- `_data/corpus/chunks.yml` — units from 73 reports
- `_data/corpus/extracts.parquet` — prompt A extracts
- `_data/corpus/phrases.parquet` — embedded phrases
- `_data/corpus/codebook.parquet` — k = 75 concern and benefit clusters
- `_data/corpus/lenses.yml` — headline lenses (run 0) and five free runs
- `_data/corpus/multiverse_arms.yml` — 220 rows (200 fingerprint over three
  AI comparisons, 10 reference, 6 cross-cutting, and the distance and
  temporal rows)

The CLI record is under `_runs/<run_id>/run.yml`. Stage pages also show
the check values.

To watch a run:

```bash
.venv/bin/referia serve --root . --port 8002 \
  --compute-profile development --candidate-path _compute
```

Open `http://127.0.0.1:8002/`. Each stage is a permalink (`/01_chunk/`
is `01_chunk.md`).

## Expected primary results (2026-12-25)

These results predate CIP-0005: 71 reports, the earlier labels, one AI
comparison and no excluded domain. Restate them after the next primary run.

These are the temperature-0 prompt A, k = 75 results. Extract, embed and
the later estimators ran on that extract. AI is the `technology` label
(44 reports). Fingerprint gaps use the technology-weighted baseline,
lens run 0 and the constrained σ² rule. Gaps are percentage points.

Compare a rerun in this order: stage counts, then the headline
directions and "holds if" rules, then the point values. Chunk count is
fixed by the corpus files. Extract and embed run at temperature 0, so
those counts should land close to the table. Cluster labels use
gpt-4o-mini at temperature 0. Lens grouping uses temperature 0.7, so
lens names and gap sizes can move. The concern temporal p-values sit
near 0.05 (0.082 across windows, 0.0805 at the ChatGPT split); a rerun
can cross that line.

### Stage counts

| Stage | Check or store | Expected | Check currently expects |
|-------|----------------|----------|-------------------------|
| `01_chunk` | reports | 71 | 73 (CIP-0005) |
| `01_chunk` | chunks | 12,172 | 10,047 ± 20% |
| `02_extract` | chunks with concerns | 6,494 | 6,542 ± 20% |
| `02_extract` | chunks with benefits | 4,087 | 2,671 ± 20% |
| `02_embed` | concern phrases | 25,569 | 19,384 ± 20% |
| `02_embed` | benefit phrases | 15,466 | 7,815 ± 20% |
| `03_cluster` | clustered phrases | 36,765 | 27,199 ± 20% |
| `03_cluster` | concern clusters | 75 | 75 |
| `03_cluster` | benefit clusters | 75 | 75 |
| `10_arms` | arm rows | 94 | 220 (CIP-0005) |

A check whose expected result sits outside its current expect needs
`--accept` on the primary run: chunks, chunks with benefits, concern
phrases, benefit phrases, and clustered phrases. Chunks with concerns
land inside the 20% band around 6,542, so that check passes. Reports,
cluster counts and arm rows pass without an accept. `overnight.zsh`
still passes `--accept` for chunks with concerns; that extra flag is
harmless.

Cluster sizes on that run: concerns 120–801 (median 301); benefits
63–491 (median 195). `05_shared` used 70 reports.

### Headline findings

These are the values in `_data/10_multiverse/findings.yml`. A finding
holds when it meets the rule in the last column.

| Group | Finding | Primary value | Holds if |
|-------|---------|---------------|----------|
| Shared structure | Most concern clusters are cross-cutting | 46 of 75 (0.613) | Proportion above 0.5 |
| Shared structure | Most benefit clusters are cross-cutting | 53 of 75 (0.707) | Proportion above 0.5 |
| Shared structure | Technology adds little beyond document variation | Coverage permutation p = 0.908 (concern), 0.995 (benefit) | p ≥ 0.05 |
| AI distinctiveness | Report composition differs between AI and non-AI | PERMANOVA R² 16.9%, p = 0.0001 (concern) | p < 0.05 |
| AI distinctiveness | AI over-indexes on concern lenses Privacy and Data Security, Trust and Mistrust, Inequality and Access | +11.92, +1.69, +1.16 | Gap positive |
| AI distinctiveness | AI under-indexes on concern lenses Long-Term Implications, Safety and Well-being, Social Impacts, Innovation Versus Regulation | −2.03, −9.35, −3.60, −2.15 | Gap negative |
| AI distinctiveness | AI over-indexes on benefit lenses Technology Efficiency, Trust and Transparency, Access and Equity | +5.37, +4.36, +2.58 | Gap positive |
| AI distinctiveness | AI under-indexes on benefit lenses Environmental Sustainability, Economic Impact | −8.91, −2.87 | Gap negative |
| AI distinctiveness | Concern-cluster gaps | Data Use and Sharing Concerns +3.61; Data Privacy Concerns +2.95; Concerns about Automated Decision-Making +0.93 | Gap positive |
| Temporal stability | Spread of AI concerns stays wide | Normalised entropy 0.926–0.939 | Entropy ≥ 0.9 in every window |
| Temporal stability | No regime shift across windows | PERMANOVA p = 0.082 (concern), 0.167 (benefit) | p ≥ 0.05 |
| Temporal stability | No regime shift at the ChatGPT split | p = 0.0805 (concern), 0.332 (benefit) | p ≥ 0.05 |

Further stage detail is in `METHODS_MAP.md` under "Primary run,
temperature 0, 2026-12-25": Jaccard lens stability 0.42 (concern) and
0.39 (benefit); technology PERMANOVA R² 32.3% (p = 0.0001).

If a cluster label in the table is missing after a rerun, the finding
that names it is not found until the findings file is restated from the
new primary. Duplicate labels cannot be named.

## After the primary run

Restate `findings.yml`, the CIP-0003 headline table and `METHODS_MAP.md`
from the new primary, set `match_min_cosine` in
`_data/10_multiverse/parameters.yml`, and commit those files. Then run
the declared variants to `10_arms` and gather on the primary with
`--only 10_multiverse`. Combined names such as `prompt_b_k60` change
both `prompt_variant` and `n_vq`; those B and C grain folders reuse the
existing B or C extracts and embeddings. `k60`, `k90` and `k105`
change `n_vq` on prompt A; `prompt_b` and `prompt_c` change
`prompt_variant` at k = 75. B and C also run at k = 60, 90 and 105.
k = 120 is omitted: prompt B and prompt C each have k = 105 benefit
clusters below 30 phrases. `10_multiverse` is primary-only. The gathered
grid is 1,440 configurations and twelve branches for the primary AI
comparison. The two supplementary comparisons bring the fingerprint results
to 1,200 per kind (CIP-0005).

## Related

- Approach: [mlatcl/dods](https://github.com/mlatcl/dods)
- Sibling study: [mlatcl/dods-ai-dialogue](https://github.com/mlatcl/dods-ai-dialogue)
- Tool: [lawrennd/referia](https://github.com/lawrennd/referia) / lynguine
