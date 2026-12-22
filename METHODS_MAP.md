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
| Paragraph chunks; split/repack >500 words; drop <40 words / <80 chars; sparse sentence fallback | `01_chunk` (`document_segment`, `pub_dialogue.v1`) | 10,047 chunks; 47.6% AI |

---

## 1. Extract concerns and benefits

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| Two LLM passes, gpt-4o-mini, temp 0; 3–10 word phrases | `02_extract` | — |
| Tech-term filter (word boundary) | `02_extract` / `analysis.tech_filter` | — |
| Truncate input at 8,000 chars | `02_extract` parameters | — |
| Retained phrase counts | `02_extract` output | 19,384 concerns; 7,815 benefits |

---

## 2. Embed, cluster, lenses

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| `text-embedding-3-large` + L2 | `02_embed` | — |
| K-means k=75, seed 42, 10 inits; separate concern/benefit | `03_cluster` | Cluster size ranges in Results |
| Label from 8 nearest phrases (no tech names) | `03_cluster` | Table 4 largest clusters |
| LLM lenses 8–12; five runs; canonical Table 5 names; PPCA + σ² | `04_grain` | Table 5 lens lists |

---

## 3. Address questions

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| Cross-cutting coverage (≥ half mean in ≥ ceil(0.5×T) techs); 1000 perms | `05_shared` | 48/75 concern, 37/75 benefit cross-cutting |
| Report EMD; cosine ground on centroids; MDS; PERMANOVA 9999; PERMDISP | `06_distance` | Distance map / tech association |
| AI vs non-AI gaps (tech-weighted / pooled / doc-weighted) | `07_fingerprint` | §3 pp gaps |
| AI windows; normalised entropy; temporal PERMANOVA; ChatGPT split | `08_temporal` | High entropy; no regime shift |

---

## 4. Robustness

| Write-up | This stage | Grain target |
|----------|------------|--------------|
| Prompt A/B/C on 198 chunks | `09_prompt_sensitivity` | Pairwise agreement ~0.90–0.92 |
| 600 multiverse configs | `10_multiverse` | Directional stability of headlines |
| Phrase floors; prominence thresholds; drop thin techs; AI/Data split | `11_corpus_sensitivity` | Supplementary tables |

---

## Deliberate differences from dods-ai-dialogue

- Source units are **PDF body chunks** (`pub_dialogue.v1`), not chatbot/workshop DOCX dialogue units.
- Extract is **concern + benefit only** (no condition pass).
- Clustering is **k-means** as named in the write-up (not VQ analogue).
- Document similarity for technology association is **EMD with cosine ground**, not Part-A JSD.
