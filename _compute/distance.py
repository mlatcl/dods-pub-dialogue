"""Candidates: report-level EMD, Classical MDS, PERMANOVA, and PERMDISP (write-up §5.2)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from _compute.clusters import as_matrix
from analysis.comparison import compared_mask, parse_labels, roster_summary
from analysis.emd import (
    classical_mds,
    cosine_ground_cost,
    emd_distance_matrix,
    euclidean_ground_cost,
    permanova,
    permdisp,
)

TECH_PALETTE = [
    "#1f77b4",  # AI
    "#d62728",
    "#2ca02c",
    "#9467bd",
    "#ff7f0e",
    "#8c564b",
    "#e377c2",
    "#17becf",
    "#bcbd22",
    "#7f7f7f",
    "#393b79",
]


def _ground_cost_from_metric(centroids: np.ndarray, metric: str) -> np.ndarray:
    m = metric.lower().strip()
    if m in {"cosine", "cos", ""}:
        return cosine_ground_cost(centroids)
    if m in {"euclidean", "l2"}:
        return euclidean_ground_cost(centroids)
    raise ValueError(f"Unsupported ground_metric {metric!r}; expected 'cosine' or 'euclidean'.")


def _pairwise_regimes(
    d_mat: np.ndarray,
    tech_labels: Sequence[str],
    *,
    ai_label: str = "AI",
) -> Dict[str, Dict[str, float]]:
    n = d_mat.shape[0]
    buckets: Dict[str, List[float]] = {
        "within_ai": [],
        "within_same_non_ai": [],
        "between_ai_non_ai": [],
        "between_diff_non_ai": [],
        "all_pairs": [],
    }
    for i in range(n):
        ti = tech_labels[i]
        for j in range(i + 1, n):
            tj = tech_labels[j]
            val = float(d_mat[i, j])
            buckets["all_pairs"].append(val)
            if ti == ai_label and tj == ai_label:
                buckets["within_ai"].append(val)
            elif ti != ai_label and tj != ai_label:
                if ti == tj:
                    buckets["within_same_non_ai"].append(val)
                else:
                    buckets["between_diff_non_ai"].append(val)
            else:
                buckets["between_ai_non_ai"].append(val)

    out: Dict[str, Dict[str, float]] = {}
    for key, vals in buckets.items():
        if vals:
            arr = np.asarray(vals, dtype=float)
            out[key] = {
                "n_pairs": int(arr.size),
                "mean": float(arr.mean()),
                "sd": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
                "median": float(np.median(arr)),
            }
        else:
            out[key] = {"n_pairs": 0, "mean": 0.0, "sd": 0.0, "median": 0.0}
    return out


def _distance_for_kind(
    counts: np.ndarray,
    centroids: np.ndarray,
    tech_labels: List[str],
    *,
    ground_metric: str,
    permanova_permutations: int,
    run_permdisp: bool,
    mds_components: int,
    seed: int,
    compared: Sequence[bool],
) -> tuple[np.ndarray, Dict[str, Any]]:
    cost = _ground_cost_from_metric(centroids, ground_metric)
    # The tests cover reports in the technology comparisons with >= 1 phrase of this
    # kind. The matrix and the map keep every report.
    active_mask = (counts.sum(axis=1) > 0.0) & np.asarray(compared, dtype=bool)
    d_full = emd_distance_matrix(counts, cost, max_workers=4)

    d_act = d_full[np.ix_(active_mask, active_mask)]
    tech_act = [t for t, ok in zip(tech_labels, active_mask.tolist()) if ok]
    ai_act = ["AI" if t == "AI" else "Non-AI" for t in tech_act]

    # Multi-report technologies (>= 3 reports)
    tech_counts: Dict[str, int] = {}
    for t in tech_act:
        tech_counts[t] = tech_counts.get(t, 0) + 1
    multi3_mask = np.array([tech_counts[t] >= 3 for t in tech_act], dtype=bool)
    d_multi3 = d_act[np.ix_(multi3_mask, multi3_mask)]
    tech_multi3 = [t for t, ok in zip(tech_act, multi3_mask.tolist()) if ok]

    mds_res = classical_mds(d_full, n_components=int(mds_components))
    perm_all = permanova(d_act, tech_act, n_permutations=int(permanova_permutations), seed=int(seed))
    perm_multi3 = permanova(
        d_multi3, tech_multi3, n_permutations=int(permanova_permutations), seed=int(seed) + 1
    )
    perm_ai = permanova(d_act, ai_act, n_permutations=int(permanova_permutations), seed=int(seed) + 2)

    if run_permdisp:
        disp_multi = permdisp(
            d_act, tech_act, n_permutations=int(permanova_permutations), seed=int(seed) + 3
        )
        disp_ai = permdisp(
            d_act, ai_act, n_permutations=int(permanova_permutations), seed=int(seed) + 4
        )
    else:
        disp_multi = None
        disp_ai = None

    return d_full, {
        "n_active_reports": int(active_mask.sum()),
        "mds": mds_res,
        "permanova_all_tech": perm_all,
        "permanova_multi_tech": perm_multi3,
        "permanova_ai_vs_non_ai": perm_ai,
        "permdisp_multi_tech": disp_multi,
        "permdisp_ai_vs_non_ai": disp_ai,
        "regimes": _pairwise_regimes(d_act, tech_act),
    }


def _mds_figure(
    doc_roster: Sequence[Mapping[str, Any]],
    dist_info: Mapping[str, Any],
    *,
    kind: str,
) -> Dict[str, Any]:
    mds = dist_info.get("mds") or {}
    coords = mds.get("coords") or []
    var_exp = mds.get("variance_explained") or [0.0, 0.0]
    if not coords or not doc_roster:
        return {}

    # Order technologies with AI first, then by report count descending
    tech_order_counts: Dict[str, int] = {}
    for row in doc_roster:
        t = str(row.get("technology", ""))
        tech_order_counts[t] = tech_order_counts.get(t, 0) + 1
    ordered_techs = sorted(
        tech_order_counts.keys(),
        key=lambda t: (0 if t == "AI" else 1, -tech_order_counts[t], t),
    )

    phrase_key = "n_concern" if kind == "concern" else "n_benefit"
    traces: List[Dict[str, Any]] = []
    for idx, tech in enumerate(ordered_techs):
        xs: List[float] = []
        ys: List[float] = []
        texts: List[str] = []
        for row, xy in zip(doc_roster, coords):
            if str(row.get("technology", "")) != tech:
                continue
            x0 = float(xy[0]) if len(xy) > 0 else 0.0
            y0 = float(xy[1]) if len(xy) > 1 else 0.0
            xs.append(x0)
            ys.append(y0)
            texts.append(
                f"{row.get('doc_id')}<br>"
                f"Technology: {tech} ({row.get('year')})<br>"
                f"{kind.capitalize()} phrases: {row.get(phrase_key, 0)}"
            )
        is_ai = tech == "AI"
        color = TECH_PALETTE[idx % len(TECH_PALETTE)]
        traces.append(
            {
                "type": "scatter",
                "mode": "markers",
                "name": f"{tech} ({len(xs)})",
                "x": xs,
                "y": ys,
                "text": texts,
                "hoverinfo": "text",
                "marker": {
                    "size": 10 if is_ai else 9,
                    "symbol": "circle" if is_ai else "diamond",
                    "color": color,
                    "opacity": 0.85,
                    "line": {"width": 1, "color": "#ffffff"},
                },
            }
        )

    v1 = 100.0 * float(var_exp[0]) if len(var_exp) > 0 else 0.0
    v2 = 100.0 * float(var_exp[1]) if len(var_exp) > 1 else 0.0
    perm_all = dist_info.get("permanova_all_tech") or {}
    r2_pct = 100.0 * float(perm_all.get("r2", 0.0))
    pval = float(perm_all.get("pvalue", 1.0))

    return {
        "data": traces,
        "layout": {
            "title": {
                "text": (
                    f"{kind.capitalize()} report EMD — Classical MDS "
                    f"({int(perm_all.get('n_groups', 0))}-domain PERMANOVA R² = {r2_pct:.1f}%, p = {pval:.4f})"
                )
            },
            "xaxis": {"title": {"text": f"MDS 1 ({v1:.1f}% positive variance)"}, "zeroline": True},
            "yaxis": {"title": {"text": f"MDS 2 ({v2:.1f}% positive variance)"}, "zeroline": True},
            "legend": {"orientation": "v"},
            "margin": {"t": 60, "b": 55},
        },
    }


def _regime_figure(
    concern_dist: Mapping[str, Any],
    benefit_dist: Mapping[str, Any],
) -> Dict[str, Any]:
    regime_keys = [
        ("within_ai", "Within AI"),
        ("within_same_non_ai", "Within same non-AI tech"),
        ("between_ai_non_ai", "Between AI & Non-AI"),
        ("between_diff_non_ai", "Between different non-AI techs"),
    ]
    c_reg = concern_dist.get("regimes") or {}
    b_reg = benefit_dist.get("regimes") or {}
    if not c_reg and not b_reg:
        return {}

    labels = [lab for _, lab in regime_keys]
    c_means = [float((c_reg.get(k) or {}).get("mean", 0.0)) for k, _ in regime_keys]
    c_sds = [float((c_reg.get(k) or {}).get("sd", 0.0)) for k, _ in regime_keys]
    b_means = [float((b_reg.get(k) or {}).get("mean", 0.0)) for k, _ in regime_keys]
    b_sds = [float((b_reg.get(k) or {}).get("sd", 0.0)) for k, _ in regime_keys]

    return {
        "data": [
            {
                "type": "bar",
                "name": "Concerns",
                "x": labels,
                "y": c_means,
                "error_y": {"type": "data", "array": c_sds, "visible": True},
                "marker": {"color": "#2b6cb0"},
            },
            {
                "type": "bar",
                "name": "Benefits",
                "x": labels,
                "y": b_means,
                "error_y": {"type": "data", "array": b_sds, "visible": True},
                "marker": {"color": "#2f855a"},
            },
        ],
        "layout": {
            "title": {"text": "Mean pairwise report EMD (±1 SD) across technology-pair regimes"},
            "barmode": "group",
            "yaxis": {"title": {"text": "Pairwise EMD (cosine ground cost)"}},
            "legend": {"orientation": "h", "y": -0.22},
            "margin": {"t": 60, "b": 75},
        },
    }


@candidate(
    "compute_document_emd",
    Spec(
        inputs={
            "doc_ids": "sequence",
            "technologies": "sequence",
            "years": "sequence",
            "kinds": "sequence",
            "cluster_ids": "sequence",
            "concern_centroids": "array",
            "benefit_centroids": "array",
            "ground_metric": "str",
            "permanova_permutations": "int",
            "run_permdisp": "bool",
            "mds_components": "int",
            "seed": "int",
            "comparison_excluded_technologies": "str",
        },
        outputs={
            "doc_roster": "sequence",
            "concern_doc_counts": "array",
            "benefit_doc_counts": "array",
            "concern_emd_matrix": "array",
            "benefit_emd_matrix": "array",
            "concern_distance": "mapping",
            "benefit_distance": "mapping",
            "distance_parameters_used": "mapping",
        },
        effect="pure-seeded",
    ),
    note="Write-up §5.2: report-level EMD with cosine ground cost, Classical MDS, PERMANOVA (9,999 perms), and PERMDISP.",
)
def compute_document_emd(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    years: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    concern_centroids: Any,
    benefit_centroids: Any,
    ground_metric: str = "cosine",
    permanova_permutations: int = 9999,
    run_permdisp: bool = True,
    mds_components: int = 2,
    seed: int = 0,
    comparison_excluded_technologies: str = "",
) -> Dict[str, Any]:
    """Compute report-level EMD matrices, MDS coordinates, PERMANOVA, and PERMDISP.

    Reports labelled with one of ``comparison_excluded_technologies`` stay in the
    matrix, the roster and the map, and are left out of the tests.
    """
    if (
        is_missing_scalar(doc_ids)
        or is_missing_scalar(technologies)
        or is_missing_scalar(years)
        or is_missing_scalar(kinds)
        or len(doc_ids) == 0
    ):
        raise ValueError(
            "compute_document_emd requires doc_ids, technologies, years, and kinds "
            "from _data/corpus/codebook.parquet (run Fit k-means by kind and Save on 03_cluster first)."
        )
    if (
        is_missing_scalar(cluster_ids)
        or is_missing_scalar(concern_centroids)
        or is_missing_scalar(benefit_centroids)
        or len(cluster_ids) == 0
    ):
        raise ValueError(
            "compute_document_emd requires cluster_ids, concern_centroids, and "
            "benefit_centroids from _data/corpus/codebook.parquet; run Fit k-means "
            "by kind and Save on 03_cluster first."
        )

    metric = clean_str(ground_metric, "cosine")
    c_cent = as_matrix(concern_centroids)
    b_cent = as_matrix(benefit_centroids)
    k_con = c_cent.shape[0]
    k_ben = b_cent.shape[0]

    doc_meta: Dict[str, tuple[str, int]] = {}
    for d, t, y in zip(doc_ids, technologies, years):
        ds = str(d)
        if ds not in doc_meta:
            doc_meta[ds] = (str(t), int(y))

    docs_sorted = sorted(doc_meta.keys())
    d_idx = {d: i for i, d in enumerate(docs_sorted)}
    n_docs = len(docs_sorted)
    tech_labels = [doc_meta[d][0] for d in docs_sorted]

    excluded = parse_labels(comparison_excluded_technologies)
    compared = compared_mask(tech_labels, excluded)

    c_counts = np.zeros((n_docs, k_con), dtype=float)
    b_counts = np.zeros((n_docs, k_ben), dtype=float)
    for d, k_raw, cid_raw in zip(doc_ids, kinds, cluster_ids):
        cid = int(cid_raw)
        i = d_idx[str(d)]
        ks = str(k_raw)
        if ks == "concern" and 0 <= cid < k_con:
            c_counts[i, cid] += 1.0
        elif ks == "benefit" and 0 <= cid < k_ben:
            b_counts[i, cid] += 1.0

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_c = pool.submit(
            _distance_for_kind,
            c_counts,
            c_cent,
            tech_labels,
            ground_metric=metric,
            permanova_permutations=int(permanova_permutations),
            run_permdisp=bool(run_permdisp),
            mds_components=int(mds_components),
            seed=int(seed),
            compared=compared,
        )
        fut_b = pool.submit(
            _distance_for_kind,
            b_counts,
            b_cent,
            tech_labels,
            ground_metric=metric,
            permanova_permutations=int(permanova_permutations),
            run_permdisp=bool(run_permdisp),
            mds_components=int(mds_components),
            seed=int(seed) + 100,
            compared=compared,
        )
        c_emd, c_dist = fut_c.result()
        b_emd, b_dist = fut_b.result()

    roster = [
        {
            "doc_id": d,
            "technology": doc_meta[d][0],
            "is_ai": bool(doc_meta[d][0] == "AI"),
            "compared": bool(compared[i]),
            "year": int(doc_meta[d][1]),
            "n_concern": int(round(float(c_counts[i].sum()))),
            "n_benefit": int(round(float(b_counts[i].sum()))),
        }
        for i, d in enumerate(docs_sorted)
    ]

    return {
        "doc_roster": roster,
        "concern_doc_counts": c_counts.astype(int).tolist(),
        "benefit_doc_counts": b_counts.astype(int).tolist(),
        "concern_emd_matrix": np.round(c_emd, 8).tolist(),
        "benefit_emd_matrix": np.round(b_emd, 8).tolist(),
        "concern_distance": c_dist,
        "benefit_distance": b_dist,
        "distance_parameters_used": {
            "ground_metric": metric,
            "permanova_permutations": int(permanova_permutations),
            "run_permdisp": bool(run_permdisp),
            "mds_components": int(mds_components),
            "seed": int(seed),
            **roster_summary(
                [d for d, ok in zip(docs_sorted, compared) if ok],
                [t for t, ok in zip(tech_labels, compared) if ok],
                excluded,
            ),
        },
    }


@candidate(
    "document_distance_views",
    Spec(
        inputs={
            "doc_roster": "any",
            "concern_emd_matrix": "any",
            "benefit_emd_matrix": "any",
            "concern_distance": "mapping",
            "benefit_distance": "mapping",
        },
        outputs={
            "distance_permanova_table": "sequence",
            "distance_tech_table": "sequence",
            "concern_mds_spec": "mapping",
            "benefit_mds_spec": "mapping",
            "emd_regime_spec": "mapping",
        },
        effect="pure",
    ),
    note="Page-ready PERMANOVA/PERMDISP tables and MDS Plotly figures for 06_distance.",
)
def document_distance_views(
    doc_roster: Any = None,
    concern_emd_matrix: Any = None,
    benefit_emd_matrix: Any = None,
    concern_distance: Mapping[str, Any] = None,  # type: ignore[assignment]
    benefit_distance: Mapping[str, Any] = None,  # type: ignore[assignment]
) -> Dict[str, Any]:
    """Build Liquid PERMANOVA/PERMDISP tables and MDS Plotly figures."""
    roster = list(doc_roster) if isinstance(doc_roster, Sequence) and not is_missing_scalar(doc_roster) else []
    c_dist = dict(concern_distance) if isinstance(concern_distance, Mapping) else {}
    b_dist = dict(benefit_distance) if isinstance(benefit_distance, Mapping) else {}
    if not roster or not c_dist or not b_dist:
        return {
            "distance_permanova_table": [],
            "distance_tech_table": [],
            "concern_mds_spec": {},
            "benefit_mds_spec": {},
            "emd_regime_spec": {},
        }

    perm_rows: List[Dict[str, Any]] = []
    for kind_label, dist in (("Concerns", c_dist), ("Benefits", b_dist)):
        disp_multi = dist.get("permdisp_multi_tech") or {}
        disp_ai = dist.get("permdisp_ai_vs_non_ai") or {}
        groupings = [
            ("All technology categories", dist.get("permanova_all_tech") or {}, disp_multi),
            ("Technologies with ≥ 3 reports", dist.get("permanova_multi_tech") or {}, disp_multi),
            ("AI vs Non-AI", dist.get("permanova_ai_vs_non_ai") or {}, disp_ai),
        ]
        for grp_name, p_res, d_res in groupings:
            perm_rows.append(
                {
                    "kind": kind_label,
                    "grouping": grp_name,
                    "n": int(p_res.get("n", 0)),
                    "n_groups": int(p_res.get("n_groups", 0)),
                    "r2_pct": round(100.0 * float(p_res.get("r2", 0.0)), 1),
                    "pseudo_f": round(float(p_res.get("pseudo_f", 0.0)), 2),
                    "permanova_p": f"{float(p_res.get('pvalue', 1.0)):.4f}",
                    "permdisp_f": (
                        f"{float(d_res['f_stat']):.2f}"
                        if d_res and "f_stat" in d_res
                        else "—"
                    ),
                    "permdisp_p": (
                        f"{float(d_res['pvalue']):.4f}"
                        if d_res and "pvalue" in d_res
                        else "—"
                    ),
                }
            )

    c_mat = np.asarray(concern_emd_matrix, dtype=float) if not is_missing_scalar(concern_emd_matrix) else np.zeros((0, 0))
    b_mat = np.asarray(benefit_emd_matrix, dtype=float) if not is_missing_scalar(benefit_emd_matrix) else np.zeros((0, 0))
    c_disp_map = ((c_dist.get("permdisp_multi_tech") or {}).get("group_mean_dispersion")) or {}
    b_disp_map = ((b_dist.get("permdisp_multi_tech") or {}).get("group_mean_dispersion")) or {}

    by_tech_indices: Dict[str, List[int]] = {}
    for i, r in enumerate(roster):
        if not r.get("compared", True):
            continue
        by_tech_indices.setdefault(str(r.get("technology", "")), []).append(i)
    ai_indices = by_tech_indices.get("AI", [])

    def mean_within(mat: np.ndarray, idxs: List[int]) -> str:
        if mat.shape[0] == 0 or len(idxs) < 2:
            return "—"
        vals = [float(mat[i, j]) for pos, i in enumerate(idxs) for j in idxs[pos + 1 :]]
        return f"{float(np.mean(vals)):.3f}" if vals else "—"

    def mean_to_ai(mat: np.ndarray, idxs: List[int], tech: str) -> str:
        if mat.shape[0] == 0 or not idxs or not ai_indices:
            return "—"
        if tech == "AI":
            return mean_within(mat, idxs)
        vals = [float(mat[i, j]) for i in idxs for j in ai_indices]
        return f"{float(np.mean(vals)):.3f}" if vals else "—"

    tech_rows: List[Dict[str, Any]] = []
    for tech, idxs in sorted(
        by_tech_indices.items(), key=lambda kv: (-len(kv[1]), kv[0])
    ):
        cd = c_disp_map.get(tech)
        bd = b_disp_map.get(tech)
        tech_rows.append(
            {
                "technology": tech,
                "n_reports": len(idxs),
                "concern_within_emd": mean_within(c_mat, idxs),
                "concern_dispersion": f"{float(cd):.3f}" if cd is not None else "—",
                "concern_to_ai_emd": mean_to_ai(c_mat, idxs, tech),
                "benefit_within_emd": mean_within(b_mat, idxs),
                "benefit_dispersion": f"{float(bd):.3f}" if bd is not None else "—",
                "benefit_to_ai_emd": mean_to_ai(b_mat, idxs, tech),
            }
        )

    return {
        "distance_permanova_table": perm_rows,
        "distance_tech_table": tech_rows,
        "concern_mds_spec": _mds_figure(roster, c_dist, kind="concern"),
        "benefit_mds_spec": _mds_figure(roster, b_dist, kind="benefit"),
        "emd_regime_spec": _regime_figure(c_dist, b_dist),
    }
