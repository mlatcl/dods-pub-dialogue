"""AI vs non-AI prominence gaps (write-up fingerprint section)."""

from __future__ import annotations

from typing import Dict, Hashable, Mapping, Sequence

import numpy as np


def technology_weighted_baseline(
    prominence: Mapping[Hashable, Mapping[Hashable, float]],
    *,
    exclude: Hashable,
    clusters: Sequence[Hashable],
) -> Dict[Hashable, float]:
    """Equal weight over non-excluded technologies."""
    techs = [t for t in prominence.keys() if t != exclude]
    if not techs:
        return {c: 0.0 for c in clusters}
    return {
        c: float(np.mean([prominence[t].get(c, 0.0) for t in techs]))
        for c in clusters
    }


def pooled_baseline(
    tech_counts: Mapping[Hashable, Mapping[Hashable, float]],
    *,
    exclude: Hashable,
    clusters: Sequence[Hashable],
) -> Dict[Hashable, float]:
    """Pool phrase counts across non-excluded technologies."""
    totals = {c: 0.0 for c in clusters}
    for tech, counts in tech_counts.items():
        if tech == exclude:
            continue
        for c, v in counts.items():
            totals[c] = totals.get(c, 0.0) + float(v)
    s = sum(totals.values())
    if s <= 0:
        return {c: 0.0 for c in clusters}
    return {c: totals.get(c, 0.0) / s for c in clusters}


def gaps_pp(
    ai_share: Mapping[Hashable, float],
    baseline: Mapping[Hashable, float],
    clusters: Sequence[Hashable],
) -> Dict[Hashable, float]:
    """Percentage-point gaps (AI − baseline) × 100."""
    return {
        c: 100.0 * (float(ai_share.get(c, 0.0)) - float(baseline.get(c, 0.0)))
        for c in clusters
    }
