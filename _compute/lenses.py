"""Candidates: LLM framing lenses and PPCA soft membership (write-up ¶39, ¶63)."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

import numpy as np

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from _compute.clusters import as_matrix
from analysis.lens_view import sigma2_figure
from analysis.lenses import (
    SIGMA2_RULES,
    SUPPORT_BAND,
    LensMapping,
    apply_repair,
    assign_to_nearest_lens,
    comembership_agreement,
    drop_empty_lenses,
    lens_bases,
    lens_prompt,
    parse_lens_mapping,
    repair_prompt,
    select_sigma2,
    sigma2_stability_curve,
    soft_weights,
    uncovered_clusters,
)

KIND_PAIRS = ("concern", "benefit")


def split_names(value: Any) -> List[str]:
    """Lens names from a ``;``-separated string or a sequence (blank/NaN → [])."""
    if is_missing_scalar(value):
        return []
    if isinstance(value, str):
        return [n.strip() for n in value.split(";") if n.strip()]
    return [str(n).strip() for n in value if not is_missing_scalar(n) and str(n).strip()]


def _group_once(
    kind: str,
    labels: Sequence[Mapping[str, str]],
    centroids: np.ndarray,
    *,
    lens_min: int,
    lens_max: int,
    lens_names: Optional[Sequence[str]],
    model: str,
    temperature: float,
    complete: Optional[Callable[..., str]],
) -> LensMapping:
    from vongole.functions.llm import llm_complete

    def ask(prompt: str) -> str:
        return llm_complete(prompt, model=model, temperature=temperature,
                            complete=complete, response_format={"type": "json_object"})

    n = len(labels)
    mapping = parse_lens_mapping(
        ask(lens_prompt(kind, labels, lens_min=lens_min, lens_max=lens_max,
                        lens_names=lens_names)),
        n,
    )
    if lens_names:
        mapping = {name: mapping.get(name, {"description": "", "cluster_ids": []})
                   for name in lens_names}
    missing = uncovered_clusters(mapping, n)
    if missing and mapping:
        mapping = apply_repair(mapping, ask(repair_prompt(kind, missing, labels, mapping)))
    if not lens_names:
        mapping = drop_empty_lenses(mapping)
    else:
        # A named lens the model left empty still needs a Gaussian; seed it
        # before nearest-lens fallback so uncovered clusters compare valid means.
        for name, entry in mapping.items():
            if not entry["cluster_ids"]:
                words = set(name.lower().replace("&", " ").split())
                scores = [len(words & set(str(lab.get("label", "")).lower().split()))
                          for lab in labels]
                entry["cluster_ids"] = [int(np.argmax(scores))]
    mapping = assign_to_nearest_lens(mapping, centroids)
    return mapping


@candidate(
    "llm_group_lenses",
    Spec(
        inputs={
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "concern_centroids": "array",
            "benefit_centroids": "array",
            "n_lens_runs": "int",
            "lens_min": "int",
            "lens_max": "int",
            "concern_lenses": "str",
            "benefit_lenses": "str",
            "model": "str",
            "temperature": "float",
        },
        outputs={
            "concern_lens_runs": "sequence",
            "benefit_lens_runs": "sequence",
            "concern_lens_headline": "mapping",
            "benefit_lens_headline": "mapping",
            "lens_stability": "mapping",
        },
        effect="external",
    ),
    note=(
        "Write-up ¶39: n_lens_runs free groupings into 8–12 lenses with multi-membership, "
        "plus a headline grouping constrained to the Table 5 lens names."
    ),
)
def llm_group_lenses(
    concern_labels: Sequence[Mapping[str, str]],
    benefit_labels: Sequence[Mapping[str, str]],
    concern_centroids: Any,
    benefit_centroids: Any,
    n_lens_runs: int = 5,
    lens_min: int = 8,
    lens_max: int = 12,
    concern_lenses: str = "",
    benefit_lenses: str = "",
    model: str = "gpt-4o-mini",
    temperature: float = 0.7,
    complete: Optional[Callable[..., str]] = None,
) -> Dict[str, Any]:
    """Free runs vary through sampling temperature; the headline run uses fixed names.

    Each mapping is ``{lens: {"description": str, "cluster_ids": [int, ...]}}``
    and covers every cluster. When no lens names are supplied the headline
    mapping is the first free run.
    """
    missing = [
        name for name, value in (
            ("concern_labels", concern_labels), ("benefit_labels", benefit_labels),
            ("concern_centroids", concern_centroids), ("benefit_centroids", benefit_centroids),
        ) if is_missing_scalar(value)
    ]
    if missing:
        raise ValueError(
            f"codebook.parquet has no {', '.join(missing)}; run 'Fit k-means by kind' and "
            "'Label clusters (LLM)' on 03_cluster, Save, then Reload this page."
        )
    resolved_model = clean_str(model, "gpt-4o-mini")
    inputs = {
        "concern": (concern_labels, as_matrix(concern_centroids), split_names(concern_lenses)),
        "benefit": (benefit_labels, as_matrix(benefit_centroids), split_names(benefit_lenses)),
    }
    from concurrent.futures import ThreadPoolExecutor

    out: Dict[str, Any] = {"lens_stability": {}}
    for kind, (labels, centroids, names) in inputs.items():
        common = dict(lens_min=int(lens_min), lens_max=int(lens_max), model=resolved_model,
                      complete=complete)
        n_free = int(n_lens_runs)
        if complete is not None or n_free <= 1:
            runs = [
                _group_once(kind, labels, centroids, lens_names=None,
                            temperature=float(temperature), **common)
                for _ in range(n_free)
            ]
            headline = (
                _group_once(kind, labels, centroids, lens_names=names, temperature=0.0, **common)
                if names else runs[0]
            )
        else:
            tasks: List[tuple[Optional[List[str]], float]] = [
                (None, float(temperature)) for _ in range(n_free)
            ]
            if names:
                tasks.append((names, 0.0))
            with ThreadPoolExecutor(max_workers=min(6, len(tasks))) as pool:
                results = list(pool.map(
                    lambda t: _group_once(kind, labels, centroids, lens_names=t[0],
                                          temperature=t[1], **common),
                    tasks,
                ))
            runs = results[:n_free]
            headline = results[n_free] if names else runs[0]
        out[f"{kind}_lens_runs"] = runs
        out[f"{kind}_lens_headline"] = headline
        stability = comembership_agreement(runs, len(labels))
        stability["n_lenses"] = [len(r) for r in runs]
        out["lens_stability"][kind] = stability
    return out


@candidate(
    "ppca_lens_soft_weights",
    Spec(
        inputs={
            "concern_centroids": "array",
            "benefit_centroids": "array",
            "concern_lens_runs": "sequence",
            "benefit_lens_runs": "sequence",
            "concern_lens_headline": "mapping",
            "benefit_lens_headline": "mapping",
            "sigma2_rules": "str",
            "sigma2_log_min": "float",
            "sigma2_log_max": "float",
            "sigma2_steps": "int",
            "support_low": "float",
            "support_high": "float",
        },
        outputs={
            "sigma2_curve": "mapping",
            "sigma2_selected": "mapping",
            "concern_lens_names": "sequence",
            "benefit_lens_names": "sequence",
            "concern_soft_weights": "array",
            "benefit_soft_weights": "array",
            "soft_weight_arms": "mapping",
            "lens_arm_names": "mapping",
        },
        effect="pure",
    ),
    note=(
        "Write-up ¶39, ¶63: PPCA Gaussian per lens on member centroids, shared σ² from "
        "the run-to-run EMD stability curve; four softness rules for the multiverse."
    ),
)
def ppca_lens_soft_weights(
    concern_centroids: Any,
    benefit_centroids: Any,
    concern_lens_runs: Sequence[LensMapping],
    benefit_lens_runs: Sequence[LensMapping],
    concern_lens_headline: LensMapping,
    benefit_lens_headline: LensMapping,
    sigma2_rules: str = ",".join(SIGMA2_RULES),
    sigma2_log_min: float = -4.0,
    sigma2_log_max: float = 2.0,
    sigma2_steps: int = 25,
    support_low: float = SUPPORT_BAND[0],
    support_high: float = SUPPORT_BAND[1],
) -> Dict[str, Any]:
    """Soft cluster→lens weights for the headline mapping and every (run, rule) arm.

    ``concern_soft_weights``/``benefit_soft_weights`` are the headline mapping
    at the constrained σ² (rows: clusters, columns: ``*_lens_names``).
    ``soft_weight_arms[kind]["run{r}/{rule}"]`` holds the multiverse arms,
    with ``r = 0`` the headline mapping and ``r ≥ 1`` the free runs.
    Outputs use plain Python lists for YAML / JSON stores (CIP-0024).
    """
    missing = [
        name for name, value in (
            ("concern_centroids", concern_centroids),
            ("benefit_centroids", benefit_centroids),
            ("concern_lens_runs", concern_lens_runs),
            ("benefit_lens_runs", benefit_lens_runs),
            ("concern_lens_headline", concern_lens_headline),
            ("benefit_lens_headline", benefit_lens_headline),
        ) if is_missing_scalar(value)
    ]
    if missing:
        raise ValueError(
            f"Missing {', '.join(missing)}; run 'Group clusters into lenses (LLM)' first."
        )
    rules_text = clean_str(sigma2_rules, ",".join(SIGMA2_RULES))
    rules = [r.strip() for r in rules_text.split(",") if r.strip()]
    grid = np.logspace(float(sigma2_log_min), float(sigma2_log_max), int(sigma2_steps))
    band = (float(support_low), float(support_high))
    inputs = {
        "concern": (as_matrix(concern_centroids), list(concern_lens_runs), concern_lens_headline),
        "benefit": (as_matrix(benefit_centroids), list(benefit_lens_runs), benefit_lens_headline),
    }
    out: Dict[str, Any] = {
        "sigma2_curve": {},
        "sigma2_selected": {},
        "soft_weight_arms": {},
        "lens_arm_names": {},
    }
    for kind, (centroids, runs, headline) in inputs.items():
        curve = sigma2_stability_curve(centroids, runs, grid)
        n_lenses = float(np.mean([len(m) for m in runs]))
        selected = {rule: select_sigma2(curve, rule, n_lenses, band) for rule in rules}
        arms = {}
        arm_names = {}
        for r, mapping in enumerate([headline] + runs):
            arm_names[f"run{r}"] = list(mapping.keys())
            bases = lens_bases(centroids, mapping)
            for rule, s2 in selected.items():
                arms[f"run{r}/{rule}"] = soft_weights(centroids, bases, s2).tolist()
        constrained = selected.get("constrained", select_sigma2(curve, "constrained", n_lenses, band))
        out["sigma2_curve"][kind] = curve
        out["sigma2_selected"][kind] = selected
        out["soft_weight_arms"][kind] = arms
        out["lens_arm_names"][kind] = arm_names
        out[f"{kind}_lens_names"] = list(headline)
        out[f"{kind}_soft_weights"] = soft_weights(
            centroids, lens_bases(centroids, headline), constrained
        ).tolist()
    return out


def _label_map(labels: Sequence[Any]) -> Dict[int, str]:
    out: Dict[int, str] = {}
    for cid, entry in enumerate(labels):
        if isinstance(entry, Mapping):
            out[cid] = str(entry.get("label", f"cluster {cid}"))
        else:
            out[cid] = str(entry)
    return out


def _size_map(sizes: Any, n_clusters: int) -> Dict[int, int]:
    if is_missing_scalar(sizes) or not isinstance(sizes, (Sequence, np.ndarray)):
        return {cid: 0 for cid in range(n_clusters)}
    seq = list(sizes)
    return {cid: int(seq[cid]) if cid < len(seq) else 0 for cid in range(n_clusters)}


def _soft_top_from_matrix(
    weights: Any,
    lens_names: Sequence[str],
    labels: Mapping[int, str],
    top: int = 3,
) -> Dict[str, str]:
    if is_missing_scalar(weights) or not isinstance(weights, (Sequence, np.ndarray)):
        return {}
    arr = np.asarray(weights, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != len(lens_names):
        return {}
    out: Dict[str, str] = {}
    for j, name in enumerate(lens_names):
        ranked = sorted(
            ((float(arr[cid, j]), cid) for cid in range(arr.shape[0])),
            reverse=True,
        )[:top]
        out[name] = "; ".join(f"{labels.get(cid, cid)} ({w:.2f})" for w, cid in ranked)
    return out


@candidate(
    "lens_grain_views",
    Spec(
        inputs={
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "concern_sizes": "any",
            "benefit_sizes": "any",
            "concern_lens_headline": "mapping",
            "benefit_lens_headline": "mapping",
            "lens_stability": "mapping",
            "sigma2_curve": "any",
            "sigma2_selected": "any",
            "concern_soft_weights": "any",
            "benefit_soft_weights": "any",
        },
        outputs={
            "concern_lens_table": "sequence",
            "benefit_lens_table": "sequence",
            "concern_sigma2_table": "sequence",
            "benefit_sigma2_table": "sequence",
            "concern_sigma2_spec": "mapping",
            "benefit_sigma2_spec": "mapping",
        },
        effect="pure",
    ),
    note="Page-ready Liquid tables and σ² Plotly specs for 04_grain.",
)
def lens_grain_views(
    concern_labels: Sequence[Any],
    benefit_labels: Sequence[Any],
    concern_sizes: Any = None,
    benefit_sizes: Any = None,
    concern_lens_headline: Mapping[str, Any] = None,  # type: ignore[assignment]
    benefit_lens_headline: Mapping[str, Any] = None,  # type: ignore[assignment]
    lens_stability: Mapping[str, Any] = None,  # type: ignore[assignment]
    sigma2_curve: Any = None,
    sigma2_selected: Any = None,
    concern_soft_weights: Any = None,
    benefit_soft_weights: Any = None,
) -> Dict[str, Any]:
    """Build Liquid-ready lens tables, σ² selection tables, and Plotly specs per kind."""
    per_kind = {
        "concern": (concern_labels, concern_sizes, concern_lens_headline or {}, concern_soft_weights),
        "benefit": (benefit_labels, benefit_sizes, benefit_lens_headline or {}, benefit_soft_weights),
    }
    curves = sigma2_curve if isinstance(sigma2_curve, Mapping) else {}
    selections = sigma2_selected if isinstance(sigma2_selected, Mapping) else {}
    stab_all = lens_stability if isinstance(lens_stability, Mapping) else {}

    out: Dict[str, Any] = {}
    for kind, (raw_labels, raw_sizes, headline, weights) in per_kind.items():
        labels = _label_map(raw_labels)
        sizes = _size_map(raw_sizes, len(raw_labels))
        lens_names = list(headline.keys())
        soft_top = _soft_top_from_matrix(weights, lens_names, labels, top=3)

        table_rows: List[Dict[str, Any]] = []
        for name, entry in headline.items():
            members = [int(c) for c in entry.get("cluster_ids", [])]
            table_rows.append(
                {
                    "lens": str(name),
                    "description": str(entry.get("description", "")),
                    "n_clusters": len(members),
                    "n_phrases": int(sum(sizes.get(c, 0) for c in members)),
                    "members": "; ".join(labels.get(c, str(c)) for c in members),
                    "soft_top": soft_top.get(name, ""),
                }
            )
        out[f"{kind}_lens_table"] = table_rows

        curve_rows = list(curves.get(kind, []) or [])
        sel_map = dict(selections.get(kind, {}) or {})
        if curve_rows and sel_map:
            support_at = {float(r["sigma2"]): float(r["mean_eff_support"]) for r in curve_rows}
            out[f"{kind}_sigma2_table"] = [
                {
                    "rule": rule,
                    "sigma2": float(sel_map[rule]),
                    "sigma2_label": f"{float(sel_map[rule]):.3g}",
                    "eff_support": float(support_at.get(float(sel_map[rule]), float("nan"))),
                }
                for rule in SIGMA2_RULES
                if rule in sel_map
            ]
            stab_kind = stab_all.get(kind, {}) if isinstance(stab_all, Mapping) else {}
            run_counts = [int(n) for n in (stab_kind.get("n_lenses", []) or [])]
            n_band = sum(run_counts) / len(run_counts) if run_counts else float(max(len(table_rows), 1))
            out[f"{kind}_sigma2_spec"] = sigma2_figure(curve_rows, sel_map, n_band, kind)
        else:
            out[f"{kind}_sigma2_table"] = []
            out[f"{kind}_sigma2_spec"] = {}
    return out

