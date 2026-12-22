"""Corpus and metadata sensitivity checks (write-up Robustness section).

Each check re-evaluates the headline report-space and shared-structure
outcomes on a variant of the corpus: a phrase floor per report, a different
relative-prominence threshold, dropping thinly represented technologies, or an
alternative technology coding. Report-level EMD matrices do not depend on the
technology labels or on which reports are kept, so they are computed once per
kind and subset for each check.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

from analysis.emd import permanova
from analysis.shared_structure import _vectorised_null_medians


@dataclass(frozen=True)
class Check:
    """One corpus variant; unset knobs take the baseline value."""

    check_id: str
    family: str
    description: str
    label_field: str
    min_phrases: int = 1
    prominence_fraction: float = 0.5
    min_reports_per_tech: int = 1


@dataclass
class KindData:
    """Report × cluster counts and the full report EMD matrix for one kind."""

    doc_ids: List[str]
    counts: np.ndarray
    emd: np.ndarray


def parse_number_list(raw: Any, cast: type = float) -> List[Any]:
    """Parse ``"20,50,100"`` or a list into numbers, keeping order."""
    if raw is None:
        return []
    if isinstance(raw, str):
        parts = [p.strip() for p in raw.split(",") if p.strip()]
    else:
        parts = list(raw)
    return [cast(p) for p in parts]


def build_checks(
    *,
    primary_field: str,
    split_field: str,
    min_phrases: Sequence[int],
    prominence_fractions: Sequence[float],
    min_reports_per_tech: int,
) -> List[Check]:
    """The write-up's robustness grid, baseline first."""
    checks = [
        Check("baseline", "baseline", "Primary coding, all reports, half-mean prominence", primary_field)
    ]
    for f in min_phrases:
        checks.append(
            Check(
                f"min_phrases_{int(f)}",
                "phrase_floor",
                f"Reports with at least {int(f)} phrases of the kind",
                primary_field,
                min_phrases=int(f),
            )
        )
    for p in prominence_fractions:
        checks.append(
            Check(
                f"prominence_{float(p):g}",
                "prominence",
                f"Presence at ≥ {100 * float(p):g}% of the cross-technology mean prominence",
                primary_field,
                prominence_fraction=float(p),
            )
        )
    if int(min_reports_per_tech) > 1:
        checks.append(
            Check(
                f"min_reports_per_tech_{int(min_reports_per_tech)}",
                "thin_technologies",
                f"Technologies with at least {int(min_reports_per_tech)} reports",
                primary_field,
                min_reports_per_tech=int(min_reports_per_tech),
            )
        )
    if split_field and split_field != primary_field:
        checks.append(
            Check(
                "metadata_split",
                "metadata",
                f"Alternative coding from `{split_field}`",
                split_field,
            )
        )
    return checks


def _regime_means(d: np.ndarray, labels: Sequence[str], ai_label: str) -> Dict[str, Optional[float]]:
    within_ai: List[float] = []
    between: List[float] = []
    n = d.shape[0]
    for i in range(n):
        for j in range(i + 1, n):
            ai_i, ai_j = labels[i] == ai_label, labels[j] == ai_label
            if ai_i and ai_j:
                within_ai.append(float(d[i, j]))
            elif ai_i != ai_j:
                between.append(float(d[i, j]))
    return {
        "within_ai_emd": float(np.mean(within_ai)) if within_ai else None,
        "between_ai_non_ai_emd": float(np.mean(between)) if between else None,
    }


def evaluate_check(
    check: Check,
    kind: str,
    data: KindData,
    labels: Mapping[str, str],
    *,
    ai_label: str = "AI",
    crosscut_tech_fraction: float = 0.5,
    n_permutations: int = 999,
    seed: int = 0,
) -> Dict[str, Any]:
    """Headline outcomes for one check and one kind."""
    phrases = data.counts.sum(axis=1)
    keep = np.array(
        [p > 0 and p >= check.min_phrases for p in phrases.tolist()], dtype=bool
    )
    doc_labels = [labels[d] for d in data.doc_ids]
    if check.min_reports_per_tech > 1:
        per_tech: Dict[str, int] = {}
        for lab, ok in zip(doc_labels, keep.tolist()):
            if ok:
                per_tech[lab] = per_tech.get(lab, 0) + 1
        keep &= np.array(
            [per_tech.get(lab, 0) >= check.min_reports_per_tech for lab in doc_labels],
            dtype=bool,
        )

    idx = np.flatnonzero(keep)
    kept_labels = [doc_labels[i] for i in idx]
    techs = sorted(set(kept_labels))
    d_sub = data.emd[np.ix_(idx, idx)]
    ai_groups = ["AI" if t == ai_label else "Non-AI" for t in kept_labels]

    perm_tech = permanova(d_sub, kept_labels, n_permutations=n_permutations, seed=seed)
    perm_ai = permanova(d_sub, ai_groups, n_permutations=n_permutations, seed=seed + 1)

    t_map = {t: i for i, t in enumerate(techs)}
    tech_idx = np.array([t_map[t] for t in kept_labels], dtype=int)
    if techs:
        obs_med, null_meds, _, _, pres = _vectorised_null_medians(
            data.counts[idx],
            tech_idx,
            len(techs),
            half_mean=True,
            prominence_fraction=check.prominence_fraction,
            n_permutations=n_permutations,
            rng=np.random.default_rng(seed + 2),
        )
        need = int(math.ceil(float(crosscut_tech_fraction) * len(techs)))
        n_cross = int((pres.sum(axis=0) >= need).sum())
        cov_p = float(np.mean(null_meds <= obs_med + 1e-12)) if null_meds.size else 1.0
    else:
        obs_med, n_cross, cov_p = 0.0, 0, 1.0

    return {
        "check_id": check.check_id,
        "family": check.family,
        "description": check.description,
        "kind": kind,
        "label_field": check.label_field,
        "n_reports": int(idx.size),
        "n_technologies": len(techs),
        "n_ai_reports": int(sum(1 for t in kept_labels if t == ai_label)),
        "n_phrases": int(round(float(phrases[idx].sum()))),
        "permanova_tech_r2": float(perm_tech["r2"]),
        "permanova_tech_p": float(perm_tech["pvalue"]),
        "permanova_ai_r2": float(perm_ai["r2"]),
        "permanova_ai_p": float(perm_ai["pvalue"]),
        **_regime_means(d_sub, kept_labels, ai_label),
        "n_cross_cutting": n_cross,
        "median_coverage": float(obs_med),
        "coverage_p": cov_p,
    }


def run_checks(
    checks: Sequence[Check],
    kinds: Mapping[str, KindData],
    labels_by_field: Mapping[str, Mapping[str, str]],
    *,
    ai_label: str = "AI",
    crosscut_tech_fraction: float = 0.5,
    n_permutations: int = 999,
    seed: int = 0,
) -> List[Dict[str, Any]]:
    """Evaluate every check for every kind; one row per (check, kind).

    Checks share permutation seeds (common random numbers), so differences
    between checks reflect the variant rather than permutation noise.
    """
    rows: List[Dict[str, Any]] = []
    for check in checks:
        for k_i, (kind, data) in enumerate(kinds.items()):
            rows.append(
                evaluate_check(
                    check,
                    kind,
                    data,
                    labels_by_field[check.label_field],
                    ai_label=ai_label,
                    crosscut_tech_fraction=crosscut_tech_fraction,
                    n_permutations=n_permutations,
                    seed=seed + 10 * k_i,
                )
            )
    return rows
