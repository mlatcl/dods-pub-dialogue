"""Candidates: per-kind k-means and LLM cluster labels (write-up ¶27, ¶38)."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence

import numpy as np

from _compute._candidate import Spec, candidate
from analysis.cluster import KINDS, kmeans_per_kind
from analysis.lenses import label_prompt, parse_label


def as_matrix(value: Any) -> np.ndarray:
    """Stack a list of embedding vectors (or a 2-D array) into a float matrix."""
    if isinstance(value, np.ndarray) and value.ndim == 2:
        return value.astype(float)
    return np.vstack([np.asarray(v, dtype=float) for v in value])


@candidate(
    "kmeans_by_kind",
    Spec(
        inputs={
            "embeddings": "array",
            "phrases": "sequence",
            "kinds": "sequence",
            "n_clusters": "int",
            "seed": "int",
            "n_init": "int",
            "n_nearest": "int",
        },
        outputs={
            "cluster_ids": "array",
            "concern_centroids": "array",
            "benefit_centroids": "array",
            "concern_exemplars": "sequence",
            "benefit_exemplars": "sequence",
            "concern_sizes": "array",
            "benefit_sizes": "array",
        },
        effect="pure-seeded",
    ),
    note="Write-up ¶27: k=75 per kind on L2-normalised embeddings, seed 42, 10 inits.",
)
def kmeans_by_kind(
    embeddings: Any,
    phrases: Sequence[str],
    kinds: Sequence[str],
    n_clusters: int = 75,
    seed: int = 42,
    n_init: int = 10,
    n_nearest: int = 8,
) -> Dict[str, Any]:
    """Cluster concerns and benefits separately.

    ``cluster_ids`` is aligned with the input phrases and holds each phrase's
    kind-local cluster id (-1 for phrases that are neither kind).
    """
    fits = kmeans_per_kind(
        as_matrix(embeddings), phrases, kinds,
        n_clusters=int(n_clusters), seed=int(seed),
        n_init=int(n_init), n_nearest=int(n_nearest),
    )
    cluster_ids = np.full(len(phrases), -1, dtype=int)
    out: Dict[str, Any] = {}
    for kind in KINDS:
        fit = fits[kind]
        cluster_ids[fit["index"]] = fit["labels"]
        out[f"{kind}_centroids"] = fit["centroids"]
        out[f"{kind}_exemplars"] = fit["exemplars"]
        out[f"{kind}_sizes"] = fit["sizes"]
    out["cluster_ids"] = cluster_ids
    return out


def _label_kind(
    kind: str,
    exemplars: Sequence[Sequence[str]],
    *,
    model: str,
    temperature: float,
    complete: Optional[Callable[..., str]],
) -> List[Dict[str, str]]:
    from vongole.functions.llm import llm_complete

    labels = []
    for cid, phrases in enumerate(exemplars):
        reply = llm_complete(
            label_prompt(kind, cid, list(phrases)),
            model=model,
            temperature=temperature,
            complete=complete,
            response_format={"type": "json_object"},
        )
        labels.append(parse_label(reply, fallback=f"{kind} cluster {cid}"))
    return labels


@candidate(
    "llm_label_clusters",
    Spec(
        inputs={
            "concern_exemplars": "sequence",
            "benefit_exemplars": "sequence",
            "model": "str",
            "temperature": "float",
        },
        outputs={"concern_labels": "sequence", "benefit_labels": "sequence"},
        effect="external",
    ),
    note="Write-up ¶38: label each cluster from its 8 nearest phrases, no technology names.",
)
def llm_label_clusters(
    concern_exemplars: Sequence[Sequence[str]],
    benefit_exemplars: Sequence[Sequence[str]],
    model: str = "gpt-4o-mini",
    temperature: float = 0.0,
    complete: Optional[Callable[..., str]] = None,
) -> Dict[str, Any]:
    """One LLM call per cluster; returns ``[{label, description}, ...]`` per kind."""
    return {
        f"{kind}_labels": _label_kind(
            kind, exemplars, model=model, temperature=float(temperature), complete=complete
        )
        for kind, exemplars in (("concern", concern_exemplars), ("benefit", benefit_exemplars))
    }
