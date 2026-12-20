"""K-means on L2-normalised embeddings (write-up Identifying topics)."""

from __future__ import annotations

from typing import Tuple

import numpy as np


def l2_normalise(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    return x / norms


def fit_kmeans(
    embeddings: np.ndarray,
    *,
    n_clusters: int = 75,
    seed: int = 42,
    n_init: int = 10,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return (labels, centroids). Requires scikit-learn."""
    from sklearn.cluster import KMeans

    x = l2_normalise(embeddings)
    model = KMeans(
        n_clusters=n_clusters,
        random_state=seed,
        n_init=n_init,
    )
    labels = model.fit_predict(x)
    return labels.astype(int), np.asarray(model.cluster_centers_, dtype=float)


def nearest_phrase_indices(
    embeddings: np.ndarray,
    centroids: np.ndarray,
    *,
    n_nearest: int = 8,
) -> np.ndarray:
    """For each centroid, indices of the n nearest phrase embeddings (cosine)."""
    x = l2_normalise(embeddings)
    c = l2_normalise(centroids)
    # cosine distance = 1 - sim; for L2 unit vectors, sim = dot
    sims = c @ x.T
    return np.argsort(-sims, axis=1)[:, :n_nearest]
