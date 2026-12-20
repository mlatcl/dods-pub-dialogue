"""Temporal windows and normalised entropy (write-up)."""

from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

import numpy as np


def parse_windows(spec: str) -> List[Tuple[int, int, str]]:
    """Parse ``'2017-2020,2021-2023,2024-2026'`` into inclusive year ranges."""
    out: List[Tuple[int, int, str]] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        a, b = part.split("-", 1)
        lo, hi = int(a), int(b)
        out.append((lo, hi, part))
    return out


def assign_window(year: int, windows: Sequence[Tuple[int, int, str]]) -> str | None:
    for lo, hi, label in windows:
        if lo <= year <= hi:
            return label
    return None


def normalised_entropy(proportions: Sequence[float]) -> float:
    """Normalised Shannon entropy of a discrete distribution.

    Write-up: where p_wc is the proportion in window w for cluster c,
    and K_w is the number of clusters represented in that window.
    Uses natural log; divides by ln(K) for K>1 represented mass.
    """
    p = np.asarray(proportions, dtype=float)
    p = p[p > 0]
    if p.size == 0:
        return 0.0
    p = p / p.sum()
    k = p.size
    if k == 1:
        return 0.0
    h = float(-(p * np.log(p)).sum())
    return h / float(np.log(k))
