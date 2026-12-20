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


def emd_distance_matrix(
    distributions: np.ndarray,
    ground_cost: np.ndarray,
) -> np.ndarray:
    """Pairwise EMD between rows of ``distributions`` (simplex over k clusters).

    Uses POT ``ot.emd2`` when available; otherwise raises with install hint.
    """
    try:
        import ot
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "Python Optimal Transport (pot) is required for EMD. "
            "pip install pot"
        ) from exc

    p = np.asarray(distributions, dtype=float)
    c = np.asarray(ground_cost, dtype=float)
    n = p.shape[0]
    d = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            a = p[i]
            b = p[j]
            # Renormalise in case of numeric drift
            a = a / max(a.sum(), 1e-12)
            b = b / max(b.sum(), 1e-12)
            dist = float(ot.emd2(a, b, c))
            d[i, j] = dist
            d[j, i] = dist
    return d
