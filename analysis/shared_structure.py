"""Shared-structure / cross-cutting coverage (write-up §5.1)."""

from __future__ import annotations

import math
from typing import Dict, Hashable, Iterable, Mapping, Sequence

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
    ``half_mean`` is True (write-up primary rule).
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
        present = sum(1 for tech in techs if prominence[tech].get(c, 0.0) >= thresh)
        out[c] = present >= need
    return out


def coverage_permutation_pvalue(
    report_cluster_counts: Mapping[Hashable, Mapping[Hashable, float]],
    report_tech: Mapping[Hashable, Hashable],
    *,
    n_permutations: int = 1000,
    rng: np.random.Generator | None = None,
    tech_fraction: float = 0.5,
) -> float:
    """One-sided p: is observed median coverage lower than under shuffled labels?

    Write-up: randomly reassign technology labels to reports, keeping each
    technology's document count; large p ⇒ technology adds little structure.
    """
    rng = rng or np.random.default_rng(0)
    docs = list(report_tech.keys())
    labels = [report_tech[d] for d in docs]

    def median_coverage(label_list: Sequence[Hashable]) -> float:
        # Aggregate phrase counts to technology, then coverage count per cluster.
        tech_counts: Dict[Hashable, Dict[Hashable, float]] = {}
        for doc, lab in zip(docs, label_list):
            tech_counts.setdefault(lab, {})
            for c, v in report_cluster_counts.get(doc, {}).items():
                tech_counts[lab][c] = tech_counts[lab].get(c, 0.0) + float(v)
        prom = relative_prominence(tech_counts)
        mask = cross_cutting_mask(prom, tech_fraction=tech_fraction)
        # Coverage = fraction of techs in which cluster is present; use median over clusters.
        techs = list(prom.keys())
        clusters = list(mask.keys())
        if not clusters or not techs:
            return 0.0
        means = mean_prominence_equal_tech(prom, clusters)
        coverages = []
        for c in clusters:
            thresh = 0.5 * means[c]
            present = sum(1 for tech in techs if prom[tech].get(c, 0.0) >= thresh)
            coverages.append(present / len(techs))
        return float(np.median(coverages))

    observed = median_coverage(labels)
    null = []
    labels_arr = np.array(labels, dtype=object)
    for _ in range(n_permutations):
        shuffled = labels_arr.copy()
        rng.shuffle(shuffled)
        null.append(median_coverage(list(shuffled)))
    # One-sided: observed lower than null (more concentrated ⇒ lower coverage)
    return float(np.mean(np.asarray(null) <= observed))
