"""Document EMD with cosine ground cost on centroids (write-up)."""

from __future__ import annotations

from typing import Optional

import numpy as np


def cosine_ground_cost(centroids: np.ndarray) -> np.ndarray:
    """Pairwise cosine distance between L2-normalised cluster centroids.

    Parameters
    ----------
    centroids:
        Array of shape (k, d). Rows should already be L2-normalised
        (write-up embeds then L2-normalises; k-means on that space).
    """
    x = np.asarray(centroids, dtype=float)
    # Guard against zero rows
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    x = x / norms
    sim = np.clip(x @ x.T, -1.0, 1.0)
    return 1.0 - sim


def emd_pair(a: np.ndarray, b: np.ndarray, ground_cost: np.ndarray) -> float:
    """Exact EMD between two histograms on a shared support.

    Uses POT ``ot.emd2`` when installed, otherwise solves the transport
    linear programme with ``scipy.optimize.linprog`` (HiGHS).
    """
    a = np.maximum(np.asarray(a, dtype=float), 0.0)
    b = np.maximum(np.asarray(b, dtype=float), 0.0)
    c = np.asarray(ground_cost, dtype=float)
    sa = float(a.sum())
    sb = float(b.sum())
    if sa <= 0.0 or sb <= 0.0:
        return 0.0
    a = a / sa
    b = b / sb
    try:
        import ot

        return float(ot.emd2(a, b, c))
    except ImportError:
        pass
    from scipy.optimize import linprog

    n, m = c.shape
    rows = np.zeros((n, n * m))
    for i in range(n):
        rows[i, i * m:(i + 1) * m] = 1.0
    # Drop the largest-mass column equality so the system is full rank while
    # keeping the implied residual mass bounded well away from zero (dropping
    # cols[-1] can turn 1-ULP IEEE-754 sum drift into an infeasible LP when
    # b[-1] is near zero at small sigma2).
    pivot = int(np.argmax(b))
    keep = [j for j in range(m) if j != pivot]
    cols = np.zeros((len(keep), n * m))
    for r, j in enumerate(keep):
        cols[r, j::m] = 1.0
    a_eq = np.vstack([rows, cols])
    b_eq = np.concatenate([a, b[keep]])
    res = linprog(c.ravel(), A_eq=a_eq, b_eq=b_eq, bounds=(0, None), method="highs")
    if not res.success:
        raise RuntimeError(f"EMD linear programme failed: {res.message}")
    return max(0.0, float(res.fun))


def emd_distance_matrix(
    distributions: np.ndarray,
    ground_cost: np.ndarray,
) -> np.ndarray:
    """Pairwise EMD between rows of ``distributions`` (simplex over k clusters)."""
    p = np.asarray(distributions, dtype=float)
    c = np.asarray(ground_cost, dtype=float)
    n = p.shape[0]
    d = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            dist = emd_pair(p[i], p[j], c)
            d[i, j] = dist
            d[j, i] = dist
    return d
