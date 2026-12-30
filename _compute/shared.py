"""Candidates: shared-structure coverage & permutation test (write-up §5.1)."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from _compute._candidate import Spec, candidate, is_missing_scalar
from analysis.comparison import compared_records, parse_labels, roster_summary
from analysis.shared_structure import shared_structure_for_kind


def _label_text(entry: Any, fallback_id: int) -> str:
    if isinstance(entry, Mapping):
        text = str(entry.get("label", "")).strip()
        return text or f"Cluster {fallback_id}"
    if is_missing_scalar(entry):
        return f"Cluster {fallback_id}"
    text = str(entry).strip()
    return text or f"Cluster {fallback_id}"


def _size_list(raw_sizes: Any, n_clusters: int) -> List[int]:
    if is_missing_scalar(raw_sizes) or not isinstance(raw_sizes, (Sequence, np.ndarray)):
        return [0] * n_clusters
    seq = list(raw_sizes)
    return [int(seq[i]) if i < len(seq) else 0 for i in range(n_clusters)]


def _coverage_figure(
    concern_shared: Mapping[str, Any],
    benefit_shared: Mapping[str, Any],
) -> Dict[str, Any]:
    """Side-by-side bar distribution of technology coverage counts per cluster."""
    traces: List[Dict[str, Any]] = []
    shapes: List[Dict[str, Any]] = []
    annotations: List[Dict[str, Any]] = []

    panels = [
        ("Concerns", concern_shared, "x", "y", 0),
        ("Benefits", benefit_shared, "x2", "y2", 1),
    ]
    for title, shared, xref, yref, idx in panels:
        n_techs = int(shared.get("n_technologies", 0))
        need = int(shared.get("min_techs_required", 0))
        counts = [int(v) for v in (shared.get("present_tech_counts") or [])]
        hist = [0] * (n_techs + 1)
        for c in counts:
            if 0 <= c <= n_techs:
                hist[c] += 1
        xs_below = [k for k in range(n_techs + 1) if k < need]
        ys_below = [hist[k] for k in xs_below]
        xs_above = [k for k in range(n_techs + 1) if k >= need]
        ys_above = [hist[k] for k in xs_above]
        axis_kw = {} if idx == 0 else {"xaxis": "x2", "yaxis": "y2"}
        traces.append(
            {
                "type": "bar",
                "name": "Below cross-cutting threshold",
                "x": xs_below,
                "y": ys_below,
                "marker": {"color": "#9aa5b1"},
                "showlegend": idx == 0,
                **axis_kw,
            }
        )
        traces.append(
            {
                "type": "bar",
                "name": f"Cross-cutting (≥ {need}/{n_techs} technologies)",
                "x": xs_above,
                "y": ys_above,
                "marker": {"color": "#2b6cb0"},
                "showlegend": idx == 0,
                **axis_kw,
            }
        )
        if need > 0:
            shapes.append(
                {
                    "type": "line",
                    "xref": xref,
                    "yref": "paper",
                    "x0": need - 0.5,
                    "x1": need - 0.5,
                    "y0": 0.0,
                    "y1": 0.92,
                    "line": {"color": "#c53030", "width": 1.5, "dash": "dash"},
                }
            )
        n_cc = int(shared.get("n_cross_cutting", 0))
        n_k = int(shared.get("n_clusters", len(counts)))
        annotations.append(
            {
                "text": f"<b>{title}</b>: {n_cc}/{n_k} cross-cutting",
                "xref": "paper",
                "yref": "paper",
                "x": 0.22 if idx == 0 else 0.78,
                "y": 1.04,
                "showarrow": False,
                "font": {"size": 12},
            }
        )

    return {
        "data": traces,
        "layout": {
            "title": {"text": "Cluster coverage across technology categories"},
            "barmode": "overlay",
            "xaxis": {"domain": [0.0, 0.45], "title": {"text": "Technologies with substantive presence"}, "dtick": 1},
            "yaxis": {"title": {"text": "Clusters"}},
            "xaxis2": {"domain": [0.55, 1.0], "title": {"text": "Technologies with substantive presence"}, "dtick": 1},
            "yaxis2": {"anchor": "x2", "title": {"text": "Clusters"}},
            "shapes": shapes,
            "annotations": annotations,
            "legend": {"orientation": "h", "y": -0.22},
            "margin": {"t": 70, "b": 70},
        },
    }


def _permutation_figure(
    concern_shared: Mapping[str, Any],
    benefit_shared: Mapping[str, Any],
) -> Dict[str, Any]:
    """Side-by-side report-label permutation null vs observed median coverage."""
    traces: List[Dict[str, Any]] = []
    shapes: List[Dict[str, Any]] = []
    annotations: List[Dict[str, Any]] = []

    panels = [
        ("Concerns", concern_shared, "x", 0),
        ("Benefits", benefit_shared, "x2", 1),
    ]
    for title, shared, xref, idx in panels:
        perm = shared.get("permutation") or {}
        xs = [float(v) for v in (perm.get("null_values") or [])]
        ys = [int(c) for c in (perm.get("null_counts") or [])]
        obs = float(perm.get("observed_median_coverage", 0.0))
        pval = float(perm.get("pvalue", 1.0))
        n_perm = int(perm.get("n_permutations", 0))
        axis_kw = {} if idx == 0 else {"xaxis": "x2", "yaxis": "y2"}
        traces.append(
            {
                "type": "bar",
                "name": f"Shuffled report labels ({n_perm} perms)",
                "x": xs,
                "y": ys,
                "width": 0.03,
                "marker": {"color": "#718096"},
                "showlegend": idx == 0,
                **axis_kw,
            }
        )
        shapes.append(
            {
                "type": "line",
                "xref": xref,
                "yref": "paper",
                "x0": obs,
                "x1": obs,
                "y0": 0.0,
                "y1": 0.92,
                "line": {"color": "#c53030", "width": 2.5},
            }
        )
        annotations.append(
            {
                "text": f"<b>{title}</b>: obs {obs:.3f} · one-sided p = {pval:.3f}",
                "xref": "paper",
                "yref": "paper",
                "x": 0.22 if idx == 0 else 0.78,
                "y": 1.04,
                "showarrow": False,
                "font": {"size": 12},
            }
        )

    all_x = (
        [float(v) for v in ((concern_shared.get("permutation") or {}).get("null_values") or [])]
        + [float(v) for v in ((benefit_shared.get("permutation") or {}).get("null_values") or [])]
        + [
            float((concern_shared.get("permutation") or {}).get("observed_median_coverage", 0.5)),
            float((benefit_shared.get("permutation") or {}).get("observed_median_coverage", 0.5)),
        ]
    )
    xmin = max(0.0, min(all_x) - 0.08) if all_x else 0.0
    xmax = min(1.0, max(all_x) + 0.08) if all_x else 1.0

    return {
        "data": traces,
        "layout": {
            "title": {"text": "Permutation test of median cluster coverage (red line = observed)"},
            "xaxis": {"domain": [0.0, 0.45], "title": {"text": "Median coverage fraction"}, "range": [xmin, xmax]},
            "yaxis": {"title": {"text": "Permutations"}},
            "xaxis2": {"domain": [0.55, 1.0], "title": {"text": "Median coverage fraction"}, "range": [xmin, xmax]},
            "yaxis2": {"anchor": "x2", "title": {"text": "Permutations"}},
            "shapes": shapes,
            "annotations": annotations,
            "legend": {"orientation": "h", "y": -0.22},
            "margin": {"t": 70, "b": 70},
        },
    }


@candidate(
    "compute_shared_structure",
    Spec(
        inputs={
            "doc_ids": "sequence",
            "technologies": "sequence",
            "kinds": "sequence",
            "cluster_ids": "sequence",
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "coverage_half_mean": "bool",
            "crosscut_tech_fraction": "float",
            "n_permutations": "int",
            "seed": "int",
            "comparison_excluded_technologies": "str",
        },
        outputs={
            "concern_shared": "mapping",
            "benefit_shared": "mapping",
            "shared_parameters_used": "mapping",
        },
        effect="pure-seeded",
    ),
    note="Write-up §5.1: equal-tech cluster prominence, cross-cutting rule, and report-label permutation test.",
)
def compute_shared_structure(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    concern_labels: Sequence[Any],
    benefit_labels: Sequence[Any],
    coverage_half_mean: bool = True,
    crosscut_tech_fraction: float = 0.5,
    n_permutations: int = 1000,
    seed: int = 0,
    comparison_excluded_technologies: str = "",
) -> Dict[str, Any]:
    """Compute per-kind cross-cutting cluster coverage and permutation p-values.

    Reports labelled with one of ``comparison_excluded_technologies`` are left out.
    """
    if (
        is_missing_scalar(doc_ids)
        or is_missing_scalar(technologies)
        or is_missing_scalar(kinds)
        or len(doc_ids) == 0
    ):
        raise ValueError(
            "compute_shared_structure requires doc_ids, technologies, and kinds "
            "from _data/corpus/codebook.parquet (run Fit k-means by kind and Save on 03_cluster first)."
        )
    if (
        is_missing_scalar(cluster_ids)
        or is_missing_scalar(concern_labels)
        or is_missing_scalar(benefit_labels)
        or len(cluster_ids) == 0
        or len(concern_labels) == 0
        or len(benefit_labels) == 0
    ):
        raise ValueError(
            "compute_shared_structure requires cluster_ids, concern_labels, and "
            "benefit_labels from _data/corpus/codebook.parquet; run Fit k-means "
            "by kind, Label clusters (LLM), and Save on 03_cluster first."
        )

    excluded = parse_labels(comparison_excluded_technologies)
    technologies, doc_ids, kinds, cluster_ids = compared_records(
        technologies, excluded, doc_ids, kinds, cluster_ids
    )

    concern_shared = shared_structure_for_kind(
        doc_ids,
        technologies,
        kinds,
        cluster_ids,
        kind="concern",
        n_clusters=len(concern_labels),
        half_mean=bool(coverage_half_mean),
        tech_fraction=float(crosscut_tech_fraction),
        n_permutations=int(n_permutations),
        seed=int(seed),
    )
    benefit_shared = shared_structure_for_kind(
        doc_ids,
        technologies,
        kinds,
        cluster_ids,
        kind="benefit",
        n_clusters=len(benefit_labels),
        half_mean=bool(coverage_half_mean),
        tech_fraction=float(crosscut_tech_fraction),
        n_permutations=int(n_permutations),
        seed=int(seed) + 1,
    )
    return {
        "concern_shared": concern_shared,
        "benefit_shared": benefit_shared,
        "shared_parameters_used": {
            "coverage_half_mean": bool(coverage_half_mean),
            "crosscut_tech_fraction": float(crosscut_tech_fraction),
            "n_permutations": int(n_permutations),
            "seed": int(seed),
            **roster_summary(doc_ids, technologies, excluded),
        },
    }


@candidate(
    "shared_structure_views",
    Spec(
        inputs={
            "doc_ids": "any",
            "technologies": "any",
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "concern_sizes": "any",
            "benefit_sizes": "any",
            "concern_shared": "mapping",
            "benefit_shared": "mapping",
        },
        outputs={
            "shared_headline_table": "sequence",
            "tech_summary_table": "sequence",
            "concern_cluster_table": "sequence",
            "benefit_cluster_table": "sequence",
            "shared_coverage_spec": "mapping",
            "shared_permutation_spec": "mapping",
        },
        effect="pure",
    ),
    note="Page-ready Liquid tables and Plotly figures for 05_shared.",
)
def shared_structure_views(
    doc_ids: Any = None,
    technologies: Any = None,
    concern_labels: Sequence[Any] = (),
    benefit_labels: Sequence[Any] = (),
    concern_sizes: Any = None,
    benefit_sizes: Any = None,
    concern_shared: Mapping[str, Any] = None,  # type: ignore[assignment]
    benefit_shared: Mapping[str, Any] = None,  # type: ignore[assignment]
) -> Dict[str, Any]:
    """Build Liquid summary tables, cluster coverage tables, and Plotly specs."""
    c_sh = dict(concern_shared) if isinstance(concern_shared, Mapping) else {}
    b_sh = dict(benefit_shared) if isinstance(benefit_shared, Mapping) else {}
    if not c_sh or not b_sh:
        return {
            "shared_headline_table": [],
            "tech_summary_table": [],
            "concern_cluster_table": [],
            "benefit_cluster_table": [],
            "shared_coverage_spec": {},
            "shared_permutation_spec": {},
        }

    # Headline summary rows (Concerns & Benefits)
    headline_rows: List[Dict[str, Any]] = []
    for label_kind, sh in (("Concerns", c_sh), ("Benefits", b_sh)):
        perm = sh.get("permutation") or {}
        mean_cov = perm.get("mean_coverage") or {}
        n_k = int(sh.get("n_clusters", 0))
        n_cc = int(sh.get("n_cross_cutting", 0))
        n_t = int(sh.get("n_technologies", 0))
        need = int(sh.get("min_techs_required", 0))
        half_m = bool(sh.get("half_mean", True))
        headline_rows.append(
            {
                "kind": label_kind,
                "n_clusters": n_k,
                "n_cross_cutting": n_cc,
                "pct_cross_cutting": round(100.0 * n_cc / max(n_k, 1), 1),
                "threshold_rule": (
                    f"≥ 0.5 × mean in ≥ {need}/{n_t} techs"
                    if half_m
                    else f"> 0 in ≥ {need}/{n_t} techs"
                ),
                "observed_median_coverage": round(float(perm.get("observed_median_coverage", 0.0)), 3),
                "null_mean": round(float(perm.get("null_mean", 0.0)), 3),
                "null_interval_90": (
                    f"[{float(perm.get('null_p05', 0.0)):.3f}, "
                    f"{float(perm.get('null_p95', 0.0)):.3f}]"
                ),
                "pvalue": round(float(perm.get("pvalue", 1.0)), 3),
                "observed_mean_coverage": round(float(mean_cov.get("observed", 0.0)), 3),
                "mean_pvalue": round(float(mean_cov.get("pvalue", 1.0)), 3),
            }
        )

    # Technology volume & cluster-presence table
    doc_tech: Dict[str, str] = {}
    if not is_missing_scalar(doc_ids) and not is_missing_scalar(technologies):
        for d, t in zip(doc_ids, technologies):
            ds = str(d)
            if ds not in doc_tech:
                doc_tech[ds] = str(t)
    reports_per_tech: Dict[str, int] = {}
    for t in doc_tech.values():
        reports_per_tech[t] = reports_per_tech.get(t, 0) + 1

    all_techs = list(c_sh.get("technologies") or [])
    c_tc = c_sh.get("tech_counts") or {}
    b_tc = b_sh.get("tech_counts") or {}
    c_total = max(int(c_sh.get("total_phrases", 0)), 1)
    b_total = max(int(b_sh.get("total_phrases", 0)), 1)
    c_pres_names = c_sh.get("present_tech_names") or []
    b_pres_names = b_sh.get("present_tech_names") or []

    tech_rows: List[Dict[str, Any]] = []
    for t in all_techs:
        nc = int(sum(c_tc.get(t, [])))
        nb = int(sum(b_tc.get(t, [])))
        c_pres = sum(1 for names in c_pres_names if t in names)
        b_pres = sum(1 for names in b_pres_names if t in names)
        tech_rows.append(
            {
                "technology": str(t),
                "n_reports": int(reports_per_tech.get(str(t), 0)),
                "n_concern_phrases": nc,
                "concern_share_pct": round(100.0 * nc / c_total, 1),
                "n_benefit_phrases": nb,
                "benefit_share_pct": round(100.0 * nb / b_total, 1),
                "n_concern_present": int(c_pres),
                "n_benefit_present": int(b_pres),
            }
        )
    tech_rows.sort(key=lambda r: (-r["n_reports"], -r["n_concern_phrases"], r["technology"]))

    # Per-cluster tables (sorted by breadth across technologies, then equal-tech mean)
    def build_cluster_table(
        sh: Mapping[str, Any],
        raw_labels: Sequence[Any],
        raw_sizes: Any,
    ) -> List[Dict[str, Any]]:
        n_k = int(sh.get("n_clusters", len(raw_labels)))
        n_t = max(int(sh.get("n_technologies", 1)), 1)
        sizes = _size_list(raw_sizes, n_k)
        means = list(sh.get("equal_tech_mean") or [0.0] * n_k)
        pres_counts = list(sh.get("present_tech_counts") or [0] * n_k)
        cc_flags = list(sh.get("cross_cutting") or [False] * n_k)
        prom_by_tech = sh.get("tech_prominence") or {}
        tech_list = list(sh.get("technologies") or [])

        rows: List[Dict[str, Any]] = []
        for cid in range(n_k):
            ranked_techs = sorted(
                (
                    (float((prom_by_tech.get(t) or [0.0] * n_k)[cid]), str(t))
                    for t in tech_list
                ),
                reverse=True,
            )
            top_techs = ", ".join(
                f"{t} ({100.0 * p:.1f}%)" for p, t in ranked_techs[:3] if p > 0.0
            )
            rows.append(
                {
                    "cluster_id": int(cid),
                    "label": _label_text(raw_labels[cid] if cid < len(raw_labels) else None, cid),
                    "n_phrases": int(sizes[cid]),
                    "equal_tech_mean_pct": round(100.0 * float(means[cid]), 2),
                    "n_techs_present": int(pres_counts[cid]),
                    "coverage_pct": round(100.0 * int(pres_counts[cid]) / n_t, 1),
                    "cross_cutting": bool(cc_flags[cid]),
                    "status": "Cross-cutting" if bool(cc_flags[cid]) else "Concentrated",
                    "top_techs": top_techs or "—",
                }
            )
        rows.sort(
            key=lambda r: (
                -r["n_techs_present"],
                -r["equal_tech_mean_pct"],
                r["cluster_id"],
            )
        )
        return rows

    return {
        "shared_headline_table": headline_rows,
        "tech_summary_table": tech_rows,
        "concern_cluster_table": build_cluster_table(c_sh, concern_labels, concern_sizes),
        "benefit_cluster_table": build_cluster_table(b_sh, benefit_labels, benefit_sizes),
        "shared_coverage_spec": _coverage_figure(c_sh, b_sh),
        "shared_permutation_spec": _permutation_figure(c_sh, b_sh),
    }
