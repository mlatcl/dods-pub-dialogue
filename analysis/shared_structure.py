"""Shared-structure / cross-cutting coverage (write-up §5.1)."""

from __future__ import annotations

import math
from typing import Any, Dict, Hashable, Mapping, NamedTuple, Sequence

import numpy as np


def relative_prominence(
    counts: Mapping[Hashable, Mapping[Hashable, float]],
) -> Dict[Hashable, Dict[Hashable, float]]:
    """Per-technology cluster shares.

    ``counts[tech][cluster] = phrase count`` (or weight).
    """
    out: Dict[Hashable, Dict[Hashable, float]] = {}
    for tech, cluster_counts in counts.items():
        total = float(sum(cluster_counts.values()))
        if total <= 0:
            out[tech] = {c: 0.0 for c in cluster_counts}
        else:
            out[tech] = {c: float(v) / total for c, v in cluster_counts.items()}
    return out


def mean_prominence_equal_tech(
    prominence: Mapping[Hashable, Mapping[Hashable, float]],
    clusters: Sequence[Hashable],
) -> Dict[Hashable, float]:
    """Equal weight per technology."""
    techs = list(prominence.keys())
    if not techs:
        return {c: 0.0 for c in clusters}
    means: Dict[Hashable, float] = {}
    for c in clusters:
        means[c] = float(np.mean([prominence[t].get(c, 0.0) for t in techs]))
    return means


def cross_cutting_mask(
    prominence: Mapping[Hashable, Mapping[Hashable, float]],
    *,
    half_mean: bool = True,
    tech_fraction: float = 0.5,
) -> Dict[Hashable, bool]:
    """Cluster is cross-cutting if present in ≥ ceil(tech_fraction × T) techs.

    Presence: relative prominence ≥ half the cross-technology mean when
    ``half_mean`` is True (write-up primary rule), otherwise any non-zero
    presence (``prominence > 0``).
    """
    techs = list(prominence.keys())
    t = len(techs)
    if t == 0:
        return {}
    clusters = sorted({c for tech in techs for c in prominence[tech].keys()})
    means = mean_prominence_equal_tech(prominence, clusters)
    need = int(math.ceil(tech_fraction * t))
    out: Dict[Hashable, bool] = {}
    for c in clusters:
        thresh = 0.5 * means[c] if half_mean else 0.0
        present = sum(
            1
            for tech in techs
            if prominence[tech].get(c, 0.0) > 0.0
            and prominence[tech].get(c, 0.0) >= thresh
        )
        out[c] = present >= need
    return out


class CoverageNull(NamedTuple):
    """Coverage under the observed labels and under each permutation of them."""

    median: float
    null_medians: np.ndarray
    mean: float
    null_means: np.ndarray
    tech_counts: np.ndarray
    prominence: np.ndarray
    present: np.ndarray

    def pvalue(self, statistic: str = "median") -> float:
        """One-sided p: is observed coverage lower than under shuffled labels?"""
        observed, null = (
            (self.median, self.null_medians)
            if statistic == "median"
            else (self.mean, self.null_means)
        )
        return float(np.mean(null <= observed + 1e-12)) if null.size else 1.0


def coverage_null(
    doc_counts: np.ndarray,
    obs_tech_idx: np.ndarray,
    n_techs: int,
    *,
    half_mean: bool = True,
    prominence_fraction: float = 0.5,
    n_permutations: int = 1000,
    rng: np.random.Generator,
) -> CoverageNull:
    """Observed and permuted coverage of the clusters across technologies.

    With ``half_mean`` a cluster is present in a technology when its relative
    prominence is at least ``prominence_fraction`` of the cross-technology mean.
    """
    d_len = doc_counts.shape[0]
    doc_arange = np.arange(d_len)

    def eval_assignment(tech_assign: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float]:
        ind = np.zeros((n_techs, d_len), dtype=float)
        ind[tech_assign, doc_arange] = 1.0
        tc = ind @ doc_counts  # (T, K)
        totals = tc.sum(axis=1, keepdims=True)
        prom = np.divide(tc, totals, out=np.zeros_like(tc), where=totals > 0.0)
        if half_mean:
            mean_p = prom.mean(axis=0, keepdims=True)
            pres = (prom > 0.0) & (prom >= float(prominence_fraction) * mean_p)
        else:
            pres = prom > 0.0
        cov = pres.sum(axis=0) / float(n_techs) if n_techs > 0 else np.zeros(doc_counts.shape[1])
        med = float(np.median(cov)) if cov.size else 0.0
        mean = float(np.mean(cov)) if cov.size else 0.0
        return tc, prom, pres, med, mean

    tc_obs, prom_obs, pres_obs, obs_med, obs_mean = eval_assignment(obs_tech_idx)
    null_meds = np.empty(int(max(n_permutations, 0)), dtype=float)
    null_means = np.empty_like(null_meds)
    for b in range(len(null_meds)):
        perm = rng.permutation(obs_tech_idx)
        _, _, _, null_meds[b], null_means[b] = eval_assignment(perm)
    return CoverageNull(obs_med, null_meds, obs_mean, null_means, tc_obs, prom_obs, pres_obs)


def coverage_permutation_pvalue(
    report_cluster_counts: Mapping[Hashable, Mapping[Hashable, float]],
    report_tech: Mapping[Hashable, Hashable],
    *,
    n_permutations: int = 1000,
    rng: np.random.Generator | None = None,
    tech_fraction: float = 0.5,
    half_mean: bool = True,
) -> float:
    """One-sided p: is observed median coverage lower than under shuffled labels?

    Write-up: randomly reassign technology labels to reports, keeping each
    technology's document count; large p ⇒ technology adds little structure.
    """
    _ = tech_fraction  # retained for signature compatibility; coverage is present / T
    rng = rng or np.random.default_rng(0)
    docs = list(report_tech.keys())
    if not docs:
        return 1.0
    techs = sorted({report_tech[d] for d in docs}, key=str)
    clusters = sorted(
        {c for d in docs for c in report_cluster_counts.get(d, {}).keys()},
        key=lambda x: (str(type(x)), x),
    )
    if not techs or not clusters:
        return 1.0
    t_map = {t: i for i, t in enumerate(techs)}
    c_map = {c: j for j, c in enumerate(clusters)}
    doc_counts = np.zeros((len(docs), len(clusters)), dtype=float)
    for i, d in enumerate(docs):
        for c, v in report_cluster_counts.get(d, {}).items():
            doc_counts[i, c_map[c]] += float(v)
    obs_idx = np.array([t_map[report_tech[d]] for d in docs], dtype=int)
    return coverage_null(
        doc_counts,
        obs_idx,
        len(techs),
        half_mean=half_mean,
        n_permutations=n_permutations,
        rng=rng,
    ).pvalue()


def shared_structure_for_kind(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    *,
    kind: str,
    n_clusters: int,
    half_mean: bool = True,
    tech_fraction: float = 0.5,
    n_permutations: int = 1000,
    seed: int = 0,
) -> Dict[str, Any]:
    """Compute write-up §5.1 shared-structure metrics for one ``kind``."""
    doc_tech: Dict[str, str] = {}
    for d, t in zip(doc_ids, technologies):
        ds, ts = str(d), str(t)
        if ds not in doc_tech:
            doc_tech[ds] = ts

    all_docs = sorted(doc_tech.keys())
    all_techs = sorted(set(doc_tech.values()))
    n_techs = len(all_techs)
    n_docs = len(all_docs)
    need = int(math.ceil(float(tech_fraction) * n_techs)) if n_techs > 0 else 0

    doc_idx = {d: i for i, d in enumerate(all_docs)}
    tech_idx = {t: i for i, t in enumerate(all_techs)}
    doc_counts = np.zeros((n_docs, n_clusters), dtype=float)
    for d, k_val, cid_raw in zip(doc_ids, kinds, cluster_ids):
        if str(k_val) != kind:
            continue
        cid = int(cid_raw)
        if 0 <= cid < n_clusters:
            doc_counts[doc_idx[str(d)], cid] += 1.0

    obs_idx = np.array([tech_idx[doc_tech[d]] for d in all_docs], dtype=int)
    rng = np.random.default_rng(int(seed))
    null = coverage_null(
        doc_counts,
        obs_idx,
        n_techs,
        half_mean=bool(half_mean),
        n_permutations=int(n_permutations),
        rng=rng,
    )

    obs_med, null_meds = null.median, null.null_medians
    tc_obs, prom_obs, pres_obs = null.tech_counts, null.prominence, null.present

    equal_mean = prom_obs.mean(axis=0) if n_techs > 0 else np.zeros(n_clusters)
    present_counts = pres_obs.sum(axis=0).astype(int)
    cc_flags = (present_counts >= need) if n_techs > 0 else np.zeros(n_clusters, dtype=bool)

    if null_meds.size > 0:
        uniq_vals, uniq_counts = np.unique(np.round(null_meds, 6), return_counts=True)
        perm_summary = {
            "n_permutations": int(null_meds.size),
            "observed_median_coverage": float(obs_med),
            "null_mean": float(null_meds.mean()),
            "null_p05": float(np.percentile(null_meds, 5)),
            "null_p50": float(np.percentile(null_meds, 50)),
            "null_p95": float(np.percentile(null_meds, 95)),
            "pvalue": null.pvalue(),
            "null_values": [float(v) for v in uniq_vals.tolist()],
            "null_counts": [int(c) for c in uniq_counts.tolist()],
        }
    else:
        perm_summary = {
            "n_permutations": 0,
            "observed_median_coverage": float(obs_med),
            "null_mean": float(obs_med),
            "null_p05": float(obs_med),
            "null_p50": float(obs_med),
            "null_p95": float(obs_med),
            "pvalue": 1.0,
            "null_values": [float(obs_med)],
            "null_counts": [0],
        }

    # Declared secondary measure (CIP-0005, question 2): the median takes few values.
    null_means = null.null_means if null.null_means.size else np.array([null.mean])
    perm_summary["mean_coverage"] = {
        "observed": float(null.mean),
        "null_mean": float(null_means.mean()),
        "null_p05": float(np.percentile(null_means, 5)),
        "null_p95": float(np.percentile(null_means, 95)),
        "pvalue": null.pvalue("mean"),
    }

    present_techs_by_cluster = [
        [all_techs[t_i] for t_i in range(n_techs) if bool(pres_obs[t_i, c])]
        for c in range(n_clusters)
    ]

    return {
        "kind": kind,
        "technologies": all_techs,
        "n_technologies": int(n_techs),
        "n_reports": int(n_docs),
        "n_clusters": int(n_clusters),
        "half_mean": bool(half_mean),
        "tech_fraction": float(tech_fraction),
        "min_techs_required": int(need),
        "n_cross_cutting": int(cc_flags.sum()),
        "cross_cutting_fraction": float(cc_flags.mean()) if n_clusters > 0 else 0.0,
        "total_phrases": int(round(float(doc_counts.sum()))),
        "tech_counts": {
            all_techs[t_i]: [int(round(float(v))) for v in tc_obs[t_i].tolist()]
            for t_i in range(n_techs)
        },
        "tech_prominence": {
            all_techs[t_i]: [float(v) for v in prom_obs[t_i].tolist()]
            for t_i in range(n_techs)
        },
        "equal_tech_mean": [float(v) for v in equal_mean.tolist()],
        "present_tech_counts": [int(v) for v in present_counts.tolist()],
        "present_tech_names": present_techs_by_cluster,
        "cross_cutting": [bool(v) for v in cc_flags.tolist()],
        "permutation": perm_summary,
    }

