"""Cluster labels, framing lenses and PPCA soft membership (write-up ¶38–39, ¶63).

Pure helpers only: prompt construction, response parsing, coverage repair,
co-membership stability, PPCA lens likelihoods, the σ² stability curve and
the four σ² softness rules. LLM calls live in the ``_compute`` candidates.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from analysis.emd import emd_pair

SUPPORT_BAND: Tuple[float, float] = (0.2, 0.6)
SIGMA2_RULES: Tuple[str, ...] = ("constrained", "harder", "softer", "hard")

LensMapping = Dict[str, Dict[str, object]]


# ---------------------------------------------------------------------------
# Prompts and parsing
# ---------------------------------------------------------------------------

def label_prompt(kind: str, cluster_id: int, exemplars: Sequence[str]) -> str:
    """Prompt asking for a short label for one cluster from its nearest phrases."""
    lines = "\n".join(f"- {p}" for p in exemplars)
    return (
        f"The following phrases are {kind}s raised by members of the public in "
        f"dialogues about emerging technologies. They are the phrases nearest the "
        f"centre of one cluster.\n\n{lines}\n\n"
        "Give a short label (at most six words) and a one-sentence description "
        "of the shared idea. Do not name any specific technology. "
        'Reply as JSON: {"label": "...", "description": "..."}'
    )


def lens_prompt(
    kind: str,
    labels: Sequence[Mapping[str, str]],
    *,
    lens_min: int = 8,
    lens_max: int = 12,
    lens_names: Optional[Sequence[str]] = None,
) -> str:
    """Prompt grouping cluster labels into framing lenses (multi-membership allowed)."""
    listing = "\n".join(
        f"{i}: {lab.get('label', '')} — {lab.get('description', '')}"
        for i, lab in enumerate(labels)
    )
    if lens_names:
        names = "\n".join(f"- {n}" for n in lens_names)
        task = (
            f"Assign the clusters to exactly these {len(lens_names)} lenses, "
            f"using the names verbatim:\n{names}\n"
        )
    else:
        task = (
            f"Group the clusters into between {lens_min} and {lens_max} framing "
            "lenses: broader perspectives through which a "
            f"{kind} can be understood.\n"
        )
    return (
        f"Below are {len(labels)} clusters of public {kind}s about emerging "
        f"technologies, given as id: label — description.\n\n{listing}\n\n"
        f"{task}"
        "A cluster may belong to more than one lens. Every cluster id must "
        "appear in at least one lens. "
        'Reply as JSON: {"framing_lenses": [{"name": "...", "description": "...", '
        '"cluster_ids": [0, 1]}]}'
    )


def repair_prompt(kind: str, uncovered: Sequence[int],
                  labels: Sequence[Mapping[str, str]], mapping: LensMapping) -> str:
    """Prompt asking the model to place clusters it left out."""
    lens_list = "\n".join(f"- {n}: {v.get('description', '')}" for n, v in mapping.items())
    missing = "\n".join(
        f"{i}: {labels[i].get('label', '')} — {labels[i].get('description', '')}"
        for i in uncovered
    )
    return (
        f"These {kind} lenses already exist:\n{lens_list}\n\n"
        f"Assign each of the following clusters to one or more of these lenses, "
        f"using the lens names verbatim:\n{missing}\n\n"
        'Reply as JSON: {"assignments": [{"cluster_id": 0, "lenses": ["..."]}]}'
    )


def parse_json_object(text: str) -> dict:
    """Parse a JSON object from a model reply, tolerating code fences."""
    text = str(text).strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            text = text[start:end + 1]
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("Expected a JSON object from the model.")
    return obj


def parse_label(text: str, fallback: str) -> Dict[str, str]:
    try:
        obj = parse_json_object(text)
    except (ValueError, json.JSONDecodeError):
        return {"label": fallback, "description": str(text).strip()[:300]}
    return {
        "label": str(obj.get("label") or fallback).strip(),
        "description": str(obj.get("description") or "").strip(),
    }


def parse_lens_mapping(text: str, n_clusters: int) -> LensMapping:
    """Parse ``framing_lenses`` into ``{name: {description, cluster_ids}}``."""
    obj = parse_json_object(text)
    lenses = obj.get("framing_lenses") or obj.get("lenses") or []
    mapping: LensMapping = {}
    for entry in lenses:
        name = str(entry.get("name", "")).strip()
        if not name:
            continue
        raw = entry.get("cluster_ids", entry.get("suggested_clusters", []))
        ids = sorted({int(c) for c in raw if 0 <= int(c) < n_clusters})
        if name in mapping:
            ids = sorted(set(mapping[name]["cluster_ids"]) | set(ids))
        mapping[name] = {"description": str(entry.get("description", "")).strip(),
                         "cluster_ids": ids}
    return mapping


def apply_repair(mapping: LensMapping, text: str) -> LensMapping:
    """Merge a repair reply into ``mapping`` (unknown lens names are ignored)."""
    try:
        obj = parse_json_object(text)
    except (ValueError, json.JSONDecodeError):
        return mapping
    out = {k: {"description": v["description"], "cluster_ids": list(v["cluster_ids"])}
           for k, v in mapping.items()}
    for item in obj.get("assignments", []):
        cid = int(item.get("cluster_id", -1))
        for name in item.get("lenses", []):
            if name in out and cid >= 0 and cid not in out[name]["cluster_ids"]:
                out[name]["cluster_ids"] = sorted(out[name]["cluster_ids"] + [cid])
    return out


def uncovered_clusters(mapping: LensMapping, n_clusters: int) -> List[int]:
    covered = {int(c) for v in mapping.values() for c in v["cluster_ids"]}
    return [c for c in range(n_clusters) if c not in covered]


def assign_to_nearest_lens(mapping: LensMapping, centroids: np.ndarray) -> LensMapping:
    """Fallback: put each uncovered cluster in the non-empty lens whose mean is nearest."""
    centroids = np.asarray(centroids, dtype=float)
    missing = uncovered_clusters(mapping, centroids.shape[0])
    nonempty = {k: v for k, v in mapping.items() if v["cluster_ids"]}
    if not missing or not nonempty:
        return mapping
    names = list(nonempty)
    means = lens_means(centroids, nonempty)
    means /= np.maximum(np.linalg.norm(means, axis=1, keepdims=True), 1e-12)
    out = {k: {"description": v["description"], "cluster_ids": list(v["cluster_ids"])}
           for k, v in mapping.items()}
    for c in missing:
        x = centroids[c] / max(np.linalg.norm(centroids[c]), 1e-12)
        best = names[int(np.argmax(means @ x))]
        out[best]["cluster_ids"] = sorted(out[best]["cluster_ids"] + [c])
    return out


def drop_empty_lenses(mapping: LensMapping) -> LensMapping:
    return {k: v for k, v in mapping.items() if v["cluster_ids"]}


# ---------------------------------------------------------------------------
# Stability of lens groupings
# ---------------------------------------------------------------------------

def comembership_matrix(mapping: LensMapping, n_clusters: int) -> np.ndarray:
    """Boolean (k, k): clusters i and j share at least one lens."""
    m = np.zeros((n_clusters, len(mapping)), dtype=bool)
    for j, v in enumerate(mapping.values()):
        m[list(v["cluster_ids"]), j] = True
    co = (m.astype(int) @ m.T.astype(int)) > 0
    np.fill_diagonal(co, False)
    return co


def comembership_agreement(mappings: Sequence[LensMapping], n_clusters: int) -> dict:
    """Pairwise Jaccard agreement of co-member cluster pairs across runs."""
    mats = [comembership_matrix(m, n_clusters) for m in mappings]
    iu = np.triu_indices(n_clusters, k=1)
    pairs = []
    for a in range(len(mats)):
        for b in range(a + 1, len(mats)):
            x, y = mats[a][iu], mats[b][iu]
            union = np.logical_or(x, y).sum()
            jac = float(np.logical_and(x, y).sum() / union) if union else 1.0
            pairs.append({"run_a": a, "run_b": b, "jaccard": jac})
    values = [p["jaccard"] for p in pairs]
    return {
        "mean_jaccard": float(np.mean(values)) if values else float("nan"),
        "pairs": pairs,
    }


# ---------------------------------------------------------------------------
# PPCA lenses
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LensBasis:
    """Eigen-decomposition of one lens's member centroids, reused across σ²."""

    mean: np.ndarray
    eigvecs: np.ndarray  # (d, r) columns
    eigvals: np.ndarray  # (r,) sample-covariance eigenvalues, descending


def lens_basis(points: np.ndarray) -> LensBasis:
    points = np.asarray(points, dtype=float)
    mean = points.mean(axis=0)
    centred = points - mean
    n = points.shape[0]
    if n < 2:
        return LensBasis(mean, np.zeros((points.shape[1], 0)), np.zeros(0))
    _, s, vt = np.linalg.svd(centred, full_matrices=False)
    return LensBasis(mean, vt.T, (s ** 2) / n)


def ppca_log_likelihood(x: np.ndarray, basis: LensBasis, sigma2: float) -> np.ndarray:
    """Log density (up to a shared constant) of rows of ``x`` under a PPCA lens.

    Principal directions with sample variance above σ² are kept at that
    variance; every other direction has variance σ².
    """
    x = np.asarray(x, dtype=float)
    d = x.shape[1]
    keep = basis.eigvals > sigma2
    lam = basis.eigvals[keep]
    u = basis.eigvecs[:, keep]
    r = x - basis.mean
    proj = r @ u
    total = (r ** 2).sum(axis=1)
    maha = (proj ** 2 / lam).sum(axis=1) + (total - (proj ** 2).sum(axis=1)) / sigma2
    log_det = np.log(lam).sum() + (d - lam.size) * np.log(sigma2)
    return -0.5 * maha - 0.5 * log_det


def lens_bases(centroids: np.ndarray, mapping: LensMapping) -> List[LensBasis]:
    centroids = np.asarray(centroids, dtype=float)
    return [lens_basis(centroids[list(v["cluster_ids"])]) for v in mapping.values()]


def lens_means(centroids: np.ndarray, mapping: LensMapping) -> np.ndarray:
    centroids = np.asarray(centroids, dtype=float)
    return np.vstack([centroids[list(v["cluster_ids"])].mean(axis=0)
                      for v in mapping.values()])


def soft_weights(centroids: np.ndarray, bases: Sequence[LensBasis], sigma2: float) -> np.ndarray:
    """Posterior lens membership per cluster under a uniform prior (rows sum to 1)."""
    ll = np.column_stack([ppca_log_likelihood(centroids, b, sigma2) for b in bases])
    ll -= ll.max(axis=1, keepdims=True)
    w = np.exp(ll)
    return w / w.sum(axis=1, keepdims=True)


def effective_support(weights: np.ndarray) -> np.ndarray:
    """exp(entropy) of each row of a membership matrix."""
    with np.errstate(divide="ignore", invalid="ignore"):
        logw = np.where(weights > 0, np.log(weights), 0.0)
    return np.exp(-(weights * logw).sum(axis=1))


def _cosine_cost(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a = a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
    b = b / np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-12)
    return 1.0 - np.clip(a @ b.T, -1.0, 1.0)


def sigma2_stability_curve(
    centroids: np.ndarray,
    mappings: Sequence[LensMapping],
    sigma2_grid: Sequence[float],
) -> List[dict]:
    """For each σ²: mean effective support and mean pairwise EMD across runs.

    The EMD for a pair of runs compares each cluster's membership over the
    two runs' lenses, with cosine distance between lens means as ground cost.
    """
    centroids = np.asarray(centroids, dtype=float)
    bases = [lens_bases(centroids, m) for m in mappings]
    means = [lens_means(centroids, m) for m in mappings]
    costs = {(a, b): _cosine_cost(means[a], means[b])
             for a in range(len(mappings)) for b in range(a + 1, len(mappings))}
    curve = []
    for s2 in sigma2_grid:
        weights = [soft_weights(centroids, bs, float(s2)) for bs in bases]
        support = float(np.mean([effective_support(w).mean() for w in weights]))
        emds = [emd_pair(weights[a][c], weights[b][c], cost)
                for (a, b), cost in costs.items()
                for c in range(centroids.shape[0])]
        curve.append({
            "sigma2": float(s2),
            "mean_eff_support": support,
            "mean_emd": float(np.mean(emds)) if emds else 0.0,
        })
    return curve


def select_sigma2(
    curve: Sequence[Mapping[str, float]],
    rule: str,
    n_lenses: float,
    band: Tuple[float, float] = SUPPORT_BAND,
) -> float:
    """Apply one of the four softness rules to a stability curve.

    ``constrained`` is the minimum-EMD σ² with effective support inside
    ``band × n_lenses`` (unconstrained minimum if none qualifies);
    ``harder``/``softer`` are one grid step below/above it; ``hard`` is the
    smallest σ² on the grid.
    """
    grid = np.array([row["sigma2"] for row in curve], dtype=float)
    order = np.argsort(grid)
    grid = grid[order]
    rows = [curve[i] for i in order]
    if rule == "hard":
        return float(grid[0])
    low, high = band[0] * n_lenses, band[1] * n_lenses
    inside = [i for i, r in enumerate(rows) if low < r["mean_eff_support"] < high]
    pool = inside or list(range(len(rows)))
    best = min(pool, key=lambda i: rows[i]["mean_emd"])
    if rule == "constrained":
        return float(grid[best])
    if rule == "harder":
        return float(grid[max(best - 1, 0)])
    if rule == "softer":
        return float(grid[min(best + 1, len(grid) - 1)])
    raise ValueError(f"Unknown sigma2 rule {rule!r}; expected one of {SIGMA2_RULES}")
