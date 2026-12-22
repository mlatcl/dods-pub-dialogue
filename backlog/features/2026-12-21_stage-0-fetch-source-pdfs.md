---
id: "2026-12-21_stage-0-fetch-source-pdfs"
title: "Stage 0: fetch the corpus PDFs from their original sources"
status: "In Progress"
priority: "Medium"
created: "2026-12-21"
last_updated: "2026-12-21"
owner: "Neil Lawrence"
github_issue: ""
dependencies: []
tags: ["access", "corpus", "reproducibility"]
---

# Task: Stage 0 — fetch the corpus PDFs from their original sources

## Description

The analysis starts at `01_chunk`, which reads `files/pdfs/`. That directory is gitignored, and nothing in the repo says where the 66 PDFs came from. Someone cloning the repository cannot reproduce the analysis.

This task adds a stage 0 (`00_fetch`) that obtains the PDFs from their original publishers. It is an *access* stage in the Fynesse sense: it fetches bytes and records provenance. It does not clean, filter or interpret.

Work already done (uncommitted until this task is picked up):

- `_data/corpus/sources.yml` — one entry per corpus file: `source_url`, `kind` (`pdf` or `html_print`), `verification`, `publisher`, `title`, `sha256` of the copy the analysis ran on, and notes.
- `analysis/source_fetch.py` (library) with `scripts/fetch_sources.py` (command line) and `_compute/fetch.py` (stage 00_fetch): It reads `sources.yml`, downloads to `files/pdfs/`, falls back to the Internet Archive raw copy (`https://web.archive.org/web/2025id_/<url>`) when a publisher blocks plain downloads, retries on HTTP 429, and compares sha256 with the recorded hash.

Verification state of the 66 entries (tested by fetching all of them into a scratch directory):

| Category | Count | Meaning |
|---|---|---|
| `exact` | 39 | Downloaded bytes match the analysed copy |
| `same_document` | 19 | Same report, but the publisher has re-exported the PDF, so bytes differ |
| `title_only` | 8 | 7 browser prints of HTML pages plus the FSA GM report (matched by title) |

## Acceptance Criteria

- [x] `00_fetch.md` referia stage exists, with `_data/00_fetch/parameters.yml`, reading `_data/corpus/sources.yml` and writing a fetch log (url used, bytes, sha256, hash-match status) to the stage output store.
- [x] A `@candidate` compute function in `_compute/` wraps the logic in `scripts/fetch_sources.py` (one implementation, two entry points: `analysis/source_fetch.py` is the library, `scripts/fetch_sources.py` and `_compute/fetch.py` are thin entry points).
- [ ] `01_chunk` can run on a fresh clone after `00_fetch` without manual copying.
- [x] `html_print` entries are handled explicitly. The plan is to fetch them as HTML and convert to markdown (see `cip/cip0001.md`); until then they are reported as needing manual capture, not silently skipped.
- [ ] `same_document` hash differences are reported but do not fail the stage; the downstream chunk stage records which sha256 it ran on, so results can be tied to a specific byte version.
- [x] `tests/test_configs_smoke.py` `STAGES` includes the new stage; README documents it.

## Implementation Notes

- Keep the stage in access: no text extraction, no filtering by technology or year.
- Publisher sites behind Cloudflare return 403 or a JavaScript challenge to non-browser clients (Sciencewise, Academy of Medical Sciences). The Wayback fallback handles this, but a Wayback snapshot may not be byte-identical to the live file.
- Link rot is the long-term risk. Consider depositing the exact analysed bytes (for example a Zenodo record) as a second fallback, subject to the publishers' licences. Many are government or Sciencewise documents under open licences; check each before depositing.
- `sources.yml` is the only corpus file allowed through `.gitignore` apart from the metadata spreadsheets, because it is metadata about public documents, not the documents themselves.

## Corpus-quality flags found while locating sources

These are not fetch problems, but the source search exposed them. They should be settled in `corpus_metadata.yml` before the next full run:

- `2016_EA_Nanotechnology_and_Environment` is dated 2016 in the filename but the report is from 2006. Resolved 2026-12-21: filename kept as identifier, metadata year corrected to 2006.
- `2016_DECC_Nuclear_Disposal_Facilities` is the URSUS *evaluation* report, not the dialogue report. The dialogue report (3KQ, March 2016, 129 pp) is at `https://assets.publishing.service.gov.uk/media/5a82392940f0b62305b9322f/GDF_public_dialogue_final_report.pdf` (sha256 `5a0b9c1acc8b7b26f61e4eef9a7ba83c07882a8897d331cd7a60d3054950e229`).
- `2022_NuffieldBBSRC_Genome_Editing_Farmed_Animals` is the 4-page executive summary only. The full report (October 2022, 102 pp) is at `https://www.ukri.org/wp-content/uploads/2022/10/BBSRC-271022-NuffieldBBSRCSciencewiseDialogueGenomeEditingFarmedAnimalsOct2022.pdf` (sha256 `b21d1cbf7c97b60012da1005ef5fdaaf388bf41c0fd0a4d578d4ccfac4d46e49`).
- Both replacements were swapped in on 2026-12-21 under the same filenames, so `corpus_metadata.yml` is unchanged. The originals are in `files/replaced/` (gitignored). Cached chunks, embeddings and extractions for these two documents are stale until `01_chunk` and the downstream stages are re-run.
- The FSA GM file is also a partial document (`title_only` match).
- Document-type labelling is tracked in `2026-12-21_document-type-labels`.
- Several files are attitude surveys or trackers, not dialogues (for example the CDEI/DSIT tracker waves and `2019_BEIS_Attitudestoscience`).
- Seven files are browser prints of web pages (`kind: html_print`), so the PDF layout reflects the print stylesheet, not a publisher-designed document.

## Related

- CIP-0001: ingest web-published reports as HTML (`cip/cip0001.md`)
- Fynesse tenet: access / assess / address separation (`.cursor/rules/project_tenet_access-assess-address.mdc`)
- `scripts/build_documents_from_metadata.py` builds `_data/corpus/documents.yml` from `corpus_metadata.yml`

## Progress Updates

### 2026-12-21
Task created with Proposed status. `sources.yml` and `scripts/fetch_sources.py` written and tested against all 66 entries in a scratch directory: 58 fetched on the first pass, 7 `html_print` skipped, and one transient HTTP 429 (Bristows), which now retries and succeeds.

### 2026-12-21 (later)
DECC and Nuffield replacements swapped in and re-verified by a fresh download (hashes match). CIP-0001 written (Proposed) for the HTML route.

### 2026-12-21 (CIP-0001 branch)
Logic moved to `analysis/source_fetch.py`. `scripts/fetch_sources.py` is now a thin CLI, `_compute/fetch.py` registers `fetch_source` with `@candidate` (effect `external`), and `00_fetch.md` with `_data/00_fetch/parameters.yml` is the stage, writing `_data/corpus/fetch_log.yml`. `html_print` is reported as skipped; all seven former print entries are now `kind: html`. Tests cover both entry points offline. Remaining: a fresh-clone run of `00_fetch` then `01_chunk`, and the `same_document` provenance check in the chunk stage.
