# Methods map — write-up × referia stages

**Study:** `mlatcl/dods-pub-dialogue`  
**Source:** `2026-12-17_dialogue-analyser-write-up.docx`  
**Date:** 2026-12-17

This note restates the write-up Methods as referia stages. Estimators follow
the paper text. Prompts and the tech roster are taken from prior study
*assets* (`corpus_metadata.yml`, A/B/C prompts); analysis code is rewritten
here, not ported from `pub-dialogue` Python.

| Column | Meaning |
|--------|---------|
| Write-up | What the methods say |
| This stage | Where it lives |
| Grain target | Published / reported figure to reconstruct |

---

## 0. Roster and segmentation

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| 66 UK dialogue PDFs; 11 technology categories from metadata | `00_fetch` (`sources.yml` → `corpus_metadata.yml`) inherited by `01_chunk` | 66 reports; AI 41, … |
| Paragraph chunks; split/repack >500 words; drop <40 words / <80 chars; sparse sentence fallback | `01_chunk` (`segment_source`, `pub_dialogue.v1`) | 10,047 chunks; 47.6% AI |

---

## 1. Extract concerns and benefits

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| Two LLM passes, gpt-4o-mini, temp 0; 3–10 word phrases; up to 8 items per pass (`max_items: 8`) | `02_extract` (`llm_extract_variant`) | — |
| Tech-term filter (word boundary; skipped on `C_no_decon` prompt arm) | `02_extract` / `analysis.tech_filter` | — |
| Truncate input at 8,000 chars (`max_chars: 8000`) | `02_extract` parameters | — |
| Retained phrase counts | `02_extract` output (`extracts.parquet`) | 19,384 concerns; 7,815 benefits |

---

## 2. Embed, cluster, lenses

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| `text-embedding-3-large` + L2 (`extraction_phrases` merged on load; vectors cached on `embedded_phrases`; `current_phrases` exploded) | `02_embed` (`merge_phrase_lists`, `select_current_phrases`, `check_embed_out_of_date`, `llm_embed_extraction_phrases`) | — |
| K-means k=75, seed 42, 10 inits; separate concern/benefit | `03_cluster` (`kmeans_by_kind`) | Cluster size ranges in Results |
| Label from 8 nearest phrases (no tech names) | `03_cluster` (`llm_label_clusters`) | Table 4 largest clusters |
| LLM lenses 8–12; five free runs + canonical Table 5 names; PPCA + four σ² rules precomputed into `soft_weight_arms` | `04_grain` (`llm_group_lenses`, `ppca_lens_soft_weights`) | Table 5 lens lists |

---

## 3. Address questions

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| Cross-cutting coverage (≥ half mean in ≥ ceil(0.5×T) techs); 1000 perms | `05_shared` (`compute_shared_structure`) | 48/75 concern, 37/75 benefit cross-cutting |
| Report EMD; cosine ground on centroids; MDS; PERMANOVA 9999; PERMDISP | `06_distance` (`compute_document_emd`) | Distance map / tech association |
| AI vs non-AI gaps across `lens_run` (0..5), `sigma2_rule` (`constrained`, `harder`, `softer`, `hard`), and `baselines` (tech-weighted / pooled / doc-weighted) | `07_fingerprint` (`compute_ai_fingerprint`) | §3 pp gaps |
| AI windows; normalised entropy; temporal PERMANOVA; ChatGPT split | `08_temporal` (`compute_temporal_dynamics`) | High entropy; no regime shift |

---

## 4. Robustness

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| Prompt A/B/C on 198 chunks | `09_prompt_sensitivity` | Pairwise agreement ~0.90–0.92 |
| 1,440 multiverse configs (3 prompts × k = 60, 75, 90, 105) | `10_multiverse` | Directional stability of headlines |
| Phrase floors; prominence thresholds; drop thin techs (the AI/Data split is now a comparison in `07_fingerprint`, CIP-0005) | `11_corpus_sensitivity` | Supplementary tables |

---

## Corpus, labels and comparisons from CIP-0005

These settings apply to runs after 2026-12-30. The results of 2026-12-24 and 2026-12-25 below predate them.

| Setting | Before | Now |
|---------|--------|-----|
| Reports | 71 | 73 |
| Labels | `technology` (11) and `technology_data_split` (9) | one label, `technology`, in 11 domains; AI 24 reports, Data and digital technologies 19 |
| Technology comparisons | all reports | 71 reports in 10 domains; the 2 Science and research reports stay in the themes |
| AI compared with | all other reports | all other domains (47, primary), those without Data and digital technologies (28), and Data and digital technologies only (19) |
| Coverage permutation test | median coverage | median, with mean coverage as a declared secondary measure |
| Cross-cutting threshold at 0.5 | 6 of 11 domains | 5 of 10 domains |

---

## Primary run on 73 reports, 2026-12-31 (CIP-0005)

Prompt A, k = 75, temperature 0, with the labels and comparisons above. This is the run the variants will share. Counts still differ from the write-up's grain targets.

| Stage | Result | Write-up target |
|-------|--------|-----------------|
| `01_chunk` | 13,214 chunks from 73 reports | |
| `02_extract` | 7,212 chunks with concerns; 4,424 with benefits | |
| `02_embed` | 44,695 phrases (28,221 concern; 16,474 benefit), all clustered | 19,384 concerns; 7,815 benefits |
| `03_cluster` | k = 75 per kind; concern sizes 150–790 (median 333); benefit sizes 95–459 (median 198) | Size ranges in Results |
| `04_grain` | 5 free lens runs; Jaccard stability 0.49 (concern), 0.44 (benefit); σ² selected 0.0562 (constrained), 0.0316 (harder), 0.1 (softer), 0.0001 (hard) | Table 5 lens lists |
| `05_shared` | 53 of 75 concern and 56 of 75 benefit clusters cross-cutting (70.7%, 74.7%); permutation p for median coverage 0.106 (concern), 0.284 (benefit); for mean coverage 0.003 and 0.032; 71 reports, 10 domains | 48/75 concern, 37/75 benefit |
| `06_distance` | Concerns: technology PERMANOVA R² 41.9% (pseudo-F 4.89, p = 0.0001); AI vs non-AI R² 10.3% (pseudo-F 7.91, p = 0.0001). Benefits: 29.6% (2.85, p = 0.0001) and 5.8% (4.28, p = 0.0001) | Distance map / tech association |
| `07_fingerprint` | AI 24 reports, against 47. Largest concern gap: Safety and Well-being, 5.6% AI vs 13.2% non-AI (−7.59 pp, technology-weighted); largest benefit gap: Environmental Sustainability, 2.4% vs 8.4% (−6.03 pp) | §3 pp gaps |
| `08_temporal` | PERMANOVA across three windows: concerns R² 11.6% (p = 0.1025), benefits R² 14.2% (p = 0.037); ChatGPT split: concerns p = 0.5045, benefits p = 0.900; normalised entropy 0.926–0.935 (concern), 0.919–0.932 (benefit) | High entropy; no regime shift |

Cross-cutting counts are not directly comparable with the earlier runs, because the threshold is now five of ten domains instead of six of eleven.

The headline findings in CIP-0005 and `_data/10_multiverse/findings.yml` come from this run. The CIP lists what changed.

---

## Primary run, refreshed 2026-12-24 (CIP-0002)

The run covers `02_extract` through `08_temporal` on the filtered extracts and the split embed fields. It re-extracted three long units; all 12,172 units are current in the embed cache. Counts differ from the write-up's grain targets, so we state them here and leave the reconciliation open.

| Stage | Result | Write-up target |
|-------|--------|-----------------|
| `02_embed` | 39,745 phrases (24,810 concern; 14,935 benefit) | 19,384 concerns; 7,815 benefits |
| `03_cluster` | k = 75 per kind; concern sizes 102–932 (median 307); benefit sizes 76–509 (median 181) | Size ranges in Results |
| `04_grain` | 5 free lens runs; Jaccard stability 0.35 (concern), 0.41 (benefit); σ² selected 0.0562 (constrained), 0.0316 (harder), 0.1 (softer), 0.0001 (hard) | Table 5 lens lists |
| `05_shared` | 52 of 75 concern and 55 of 75 benefit clusters cross-cutting (69.3%, 73.3%); coverage permutation p = 0.893 (concern), 0.338 (benefit) | 48/75 concern, 37/75 benefit |
| `06_distance` | Concerns: technology PERMANOVA R² 31.8% (pseudo-F 2.74, p = 0.0001); AI vs non-AI R² 16.5% (pseudo-F 13.46, p = 0.0001) | Distance map / tech association |
| `07_fingerprint` | AI = `technology` label (44 reports). Largest concern gap: Privacy and Data Security, 17.4% AI vs 6.4% non-AI (+10.97 pp, technology-weighted); largest benefit gap: Technology Efficiency (+4.79 pp) | §3 pp gaps |
| `08_temporal` | PERMANOVA across three windows: concerns R² 6.5% (p = 0.101), benefits R² 6.3% (p = 0.132); ChatGPT split: concerns p = 0.120, benefits p = 0.658; normalised entropy 0.92–0.94 | High entropy; no regime shift |

### Privacy gap: lens sweep and AI labelling (2026-12-24)

We recomputed the concern Privacy and Data Security gap from the refreshed `codebook.parquet` and `lenses.yml` without LLM calls. Lens grouping does not change the sign; the AI label does.

- **Lens runs and σ² rules.** Across the headline lenses, the five free lens runs, the four σ² rules and the three baselines, all 72 gaps are positive (+5.9 to +15.7 pp). Each free run has a lens named Privacy and Data Security that shares 75–100% of its clusters with the headline lens, so the low mean lens stability (0.35) comes from the other lenses.
- **Single reports.** Dropping one AI report at a time leaves the technology-weighted gap between +9.5 and +11.8 pp. Restricting to the 66 documents in `documents.yml` gives +12.0 pp.
- **AI label.** Twelve of the 44 reports with `technology: AI` have `technology_data_split: Data` (data ethics, biometrics, location data, data stewardship, digital identity).

| Who counts as AI | Technology-weighted | Pooled | Document-weighted |
|---|---|---|---|
| 44 reports, data reports included (primary run) | +10.97 | +11.67 | +11.12 |
| 32 AI reports, data reports as their own technology | +0.92 | −0.41 | −0.15 |
| 32 AI reports, data reports removed | +3.59 | +5.63 | +6.91 |
| 12 data reports against everything else | +20.91 | +21.13 | +18.53 |

The split label brings the Privacy gap closer to the write-up's −3.4 pp, but it does not restore the write-up's other lens directions (Safety and Well-being stays at −3.81 pp, Trust and Mistrust at +3.80 pp). The write-up's Robustness section treats the split as a metadata sensitivity check, so the primary run keeps `technology` (CIP-0003, question 6).

Cross-cutting counts and phrase totals are the largest departures from the write-up. The temporal result matches it: high entropy and no regime shift.

## Primary run, temperature 0, 2026-12-25 (CIP-0003)

The existing variant branches were built on this run. Prompt A was re-extracted at temperature 0; the stages from `02_embed` through `10_arms` then ran on those extracts. Counts still differ from the write-up's grain targets. The privacy-gap sweep above was not recomputed on this run.

| Stage | Result | Write-up target |
|-------|--------|-----------------|
| `02_embed` | 41,035 phrases (25,569 concern; 15,466 benefit); 36,765 clustered | 19,384 concerns; 7,815 benefits |
| `03_cluster` | k = 75 per kind; concern sizes 120–801 (median 301); benefit sizes 63–491 (median 195) | Size ranges in Results |
| `04_grain` | 5 free lens runs; Jaccard stability 0.42 (concern), 0.39 (benefit); σ² selected 0.0562 (constrained), 0.0316 (harder), 0.1 (softer), 0.0001 (hard) | Table 5 lens lists |
| `05_shared` | 46 of 75 concern and 53 of 75 benefit clusters cross-cutting (61.3%, 70.7%); coverage permutation p = 0.908 (concern), 0.995 (benefit); 70 reports | 48/75 concern, 37/75 benefit |
| `06_distance` | Concerns: technology PERMANOVA R² 32.3% (pseudo-F 2.82, p = 0.0001); AI vs non-AI R² 16.9% (pseudo-F 13.79, p = 0.0001) | Distance map / tech association |
| `07_fingerprint` | AI = `technology` label (44 reports). Largest concern gap: Privacy and Data Security, 18.2% AI vs 6.3% non-AI (+11.92 pp, technology-weighted); largest benefit gap: Technology Efficiency (+5.37 pp) | §3 pp gaps |
| `08_temporal` | PERMANOVA across three windows: concerns R² 6.85% (p = 0.082), benefits R² 6.09% (p = 0.167); ChatGPT split: concerns p = 0.0805, benefits p = 0.332; normalised entropy 0.926–0.939 | High entropy; no regime shift |

The headline findings in CIP-0003 come from this run. Lens directions are unchanged from 2026-12-24. The cluster `Data Privacy and Transparency Concerns` is not in this run; the largest uniquely named concern-cluster gap is Data Use and Sharing Concerns (+3.61 pp).

---

## Deliberate differences from dods-ai-dialogue

- Source units are **PDF body chunks** (`pub_dialogue.v1`), not chatbot/workshop DOCX dialogue units.
- Extract is **concern + benefit only** (no condition pass).
- Clustering is **k-means** as named in the write-up (not VQ analogue).
- Document similarity for technology association is **EMD with cosine ground**, not Part-A JSD.
