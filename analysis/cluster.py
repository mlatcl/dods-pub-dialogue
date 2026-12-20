"""K-means on L2-normalised embeddings (write-up Identifying topics)."""

from __future__ import annotations

from typing import Dict, Sequence, Tuple

import numpy as np

KINDS = ("concern", "benefit")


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


def kmeans_per_kind(
    embeddings: np.ndarray,
    phrases: Sequence[str],
    kinds: Sequence[str],
    *,
    n_clusters: int = 75,
    seed: int = 42,
    n_init: int = 10,
    n_nearest: int = 8,
) -> Dict[str, dict]:
    """Cluster concern and benefit phrases separately (write-up ¶27).

    Returns ``{kind: {"index", "labels", "centroids", "exemplars", "sizes"}}``
    where ``index`` gives the corpus positions of that kind's phrases,
    ``labels`` are kind-local cluster ids aligned with ``index``, and
    ``exemplars`` holds the ``n_nearest`` phrases closest to each centroid.
    """
    x = np.asarray(embeddings, dtype=float)
    kinds_arr = np.asarray([str(k).lower() for k in kinds])
    phrases_arr = np.asarray([str(p) for p in phrases], dtype=object)
    out: Dict[str, dict] = {}
    for kind in KINDS:
        index = np.flatnonzero(kinds_arr == kind)
        if index.size == 0:
            raise ValueError(f"No phrases of kind {kind!r} to cluster.")
        k = min(int(n_clusters), int(index.size))
        labels, centroids = fit_kmeans(x[index], n_clusters=k, seed=seed, n_init=n_init)
        near = nearest_phrase_indices(x[index], centroids, n_nearest=n_nearest)
        exemplars = [[str(phrases_arr[index[j]]) for j in row] for row in near]
        sizes = np.bincount(labels, minlength=k).astype(int)
        out[kind] = {
            "index": index,
            "labels": labels,
            "centroids": l2_normalise(centroids),
            "exemplars": exemplars,
            "sizes": sizes,
        }
    return out
