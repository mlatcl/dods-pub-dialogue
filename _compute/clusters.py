"""Candidates: per-kind k-means and LLM cluster labels (write-up ¶27, ¶38)."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence

import numpy as np

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from analysis.cluster import KINDS, kmeans_per_kind
from analysis.lenses import label_prompt, parse_label


def as_matrix(value: Any) -> np.ndarray:
    """Stack a sequence or tall Series of embedding vectors into a float matrix."""
    if isinstance(value, np.ndarray) and value.ndim == 2:
        return value.astype(float)
    import pandas as pd

    if isinstance(value, pd.Series):
        arr = value.to_numpy()
        if len(arr) > 0 and isinstance(arr[0], np.ndarray) and arr[0].ndim == 1:
            return np.stack(arr).astype(float, copy=False)
    return np.vstack([np.asarray(v, dtype=float) for v in value])


def _plain_seq(values: Sequence[Any]) -> List[Any]:
    out: List[Any] = []
    for v in values:
        if isinstance(v, np.generic):
            out.append(v.item())
        else:
            out.append(v)
    return out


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
            "phrase_ids": "sequence",
            "unit_ids": "sequence",
            "doc_ids": "sequence",
            "technologies": "sequence",
            "technologies_data_split": "sequence",
            "years": "sequence",
        },
        outputs={
            "cluster_ids": "array",
            "global_cluster_ids": "array",
            "concern_centroids": "array",
            "benefit_centroids": "array",
            "concern_exemplars": "sequence",
            "benefit_exemplars": "sequence",
            "concern_sizes": "array",
            "benefit_sizes": "array",
            "kinds": "sequence",
            "phrase_ids": "sequence",
            "unit_ids": "sequence",
            "doc_ids": "sequence",
            "technologies": "sequence",
            "technologies_data_split": "sequence",
            "years": "sequence",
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
    phrase_ids: Sequence[Any] = (),
    unit_ids: Sequence[Any] = (),
    doc_ids: Sequence[Any] = (),
    technologies: Sequence[Any] = (),
    technologies_data_split: Sequence[Any] = (),
    years: Sequence[Any] = (),
) -> Dict[str, Any]:
    """Cluster concerns and benefits separately.

    ``cluster_ids`` holds each phrase's kind-local cluster id (``0..k-1`` per
    kind, ``-1`` otherwise) for ``cluster_assignments.parquet``.
    ``global_cluster_ids`` offsets benefit ids by ``k_concern`` so all
    ``k_concern + k_benefit`` cells remain distinct when passed to CIP-0009's
    ``vq_walk_figure``. Aligned phrase metadata sequences passed via
    ``column_args`` on ``03_cluster`` are emitted alongside ``cluster_ids`` so
    ``codebook.parquet`` carries the corpus-grain assignments for ``04_grain``
    through ``11_corpus_sensitivity`` without a separate ``records.parquet``.
    """
    fits = kmeans_per_kind(
        as_matrix(embeddings), phrases, kinds,
        n_clusters=int(n_clusters), seed=int(seed),
        n_init=int(n_init), n_nearest=int(n_nearest),
    )
    cluster_ids = np.full(len(phrases), -1, dtype=int)
    global_cluster_ids = np.full(len(phrases), -1, dtype=int)
    offset = 0
    out: Dict[str, Any] = {}
    for kind in KINDS:
        fit = fits[kind]
        cluster_ids[fit["index"]] = fit["labels"]
        global_cluster_ids[fit["index"]] = fit["labels"] + offset
        offset += int(fit["centroids"].shape[0])
        out[f"{kind}_centroids"] = fit["centroids"].tolist()
        out[f"{kind}_exemplars"] = fit["exemplars"]
        out[f"{kind}_sizes"] = fit["sizes"].tolist()
    out["cluster_ids"] = cluster_ids.tolist()
    out["global_cluster_ids"] = global_cluster_ids.tolist()
    out["kinds"] = [str(k).lower() for k in kinds]
    for key, seq in (
        ("phrase_ids", phrase_ids),
        ("unit_ids", unit_ids),
        ("doc_ids", doc_ids),
        ("technologies", technologies),
        ("technologies_data_split", technologies_data_split),
        ("years", years),
    ):
        out[key] = [] if is_missing_scalar(seq) else _plain_seq(seq)
    return out


def _label_kind(
    kind: str,
    exemplars: Sequence[Sequence[str]],
    *,
    model: str,
    temperature: float,
    complete: Optional[Callable[..., str]],
) -> List[Dict[str, str]]:
    from concurrent.futures import ThreadPoolExecutor
    from vongole.functions.llm import llm_complete

    def _one(item: tuple[int, Sequence[str]]) -> Dict[str, str]:
        cid, phrases = item
        reply = llm_complete(
            label_prompt(kind, cid, list(phrases)),
            model=model,
            temperature=temperature,
            complete=complete,
            response_format={"type": "json_object"},
        )
        return parse_label(reply, fallback=f"{kind} cluster {cid}")

    items = list(enumerate(exemplars))
    if complete is not None or len(items) <= 1:
        return [_one(item) for item in items]
    with ThreadPoolExecutor(max_workers=min(12, len(items))) as pool:
        return list(pool.map(_one, items))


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
    missing = [
        name for name, value in (
            ("concern_exemplars", concern_exemplars),
            ("benefit_exemplars", benefit_exemplars),
        ) if is_missing_scalar(value)
    ]
    if missing:
        raise ValueError(
            f"Missing {', '.join(missing)}; run 'Fit k-means by kind' first."
        )
    resolved_model = clean_str(model, "gpt-4o-mini")
    return {
        f"{kind}_labels": _label_kind(
            kind, exemplars, model=resolved_model,
            temperature=float(temperature), complete=complete,
        )
        for kind, exemplars in (("concern", concern_exemplars), ("benefit", benefit_exemplars))
    }
