"""Candidates: AI vs non-AI cluster and framing-lens prominence gaps (write-up §5.2)."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from _compute.clusters import as_matrix
from analysis.comparison import (
    COMPARISONS,
    PRIMARY_COMPARISON,
    compared_records,
    comparison_groups,
    parse_labels,
    roster_summary,
)
from analysis.fingerprint import (
    gaps_pp,
    pooled_baseline,
    select_lens_arm,
    technology_weighted_baseline,
)
from analysis.shared_structure import relative_prominence


def _label_text(entry: Any, fallback_id: int) -> str:
    if isinstance(entry, Mapping):
        text = str(entry.get("label", "")).strip()
        return text or f"Cluster {fallback_id}"
    if is_missing_scalar(entry):
        return f"Cluster {fallback_id}"
    text = str(entry).strip()
    return text or f"Cluster {fallback_id}"


def _parse_baselines(spec: Any) -> List[str]:
    text = clean_str(spec, "technology_weighted,pooled,document_weighted")
    out = [p.strip() for p in text.split(",") if p.strip()]
    return out or ["technology_weighted", "pooled", "document_weighted"]


def _fingerprint_for_kind(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    *,
    kind: str,
    n_clusters: int,
    lens_names: Sequence[str],
    soft_weights_mat: np.ndarray,
    baselines: Sequence[str],
    ai_label: str,
) -> Dict[str, Any]:
    doc_tech: Dict[str, str] = {}
    for d, t in zip(doc_ids, technologies):
        ds = str(d)
        if ds not in doc_tech:
            doc_tech[ds] = str(t)
    docs_sorted = sorted(doc_tech.keys())
    d_idx = {d: i for i, d in enumerate(docs_sorted)}

    doc_counts = np.zeros((len(docs_sorted), n_clusters), dtype=float)
    tech_counts: Dict[str, Dict[int, float]] = {}
    for d, t, k_raw, cid_raw in zip(doc_ids, technologies, kinds, cluster_ids):
        if str(k_raw) != kind:
            continue
        cid = int(cid_raw)
        if 0 <= cid < n_clusters:
            ds, ts = str(d), str(t)
            doc_counts[d_idx[ds], cid] += 1.0
            bucket = tech_counts.setdefault(ts, {c: 0.0 for c in range(n_clusters)})
            bucket[cid] = bucket.get(cid, 0.0) + 1.0

    clusters = list(range(n_clusters))
    prom_by_tech = relative_prominence(tech_counts)
    ai_phrase_map = prom_by_tech.get(ai_label, {c: 0.0 for c in clusters})
    ai_phrase_vec = np.array([float(ai_phrase_map.get(c, 0.0)) for c in clusters], dtype=float)

    # Equal-report profiles for document_weighted comparison
    doc_totals = doc_counts.sum(axis=1, keepdims=True)
    doc_profiles = np.divide(
        doc_counts, doc_totals, out=np.zeros_like(doc_counts), where=doc_totals > 0.0
    )
    ai_doc_mask = np.array(
        [doc_tech[d] == ai_label and doc_totals[i, 0] > 0.0 for i, d in enumerate(docs_sorted)],
        dtype=bool,
    )
    non_ai_doc_mask = np.array(
        [doc_tech[d] != ai_label and doc_totals[i, 0] > 0.0 for i, d in enumerate(docs_sorted)],
        dtype=bool,
    )
    ai_doc_vec = doc_profiles[ai_doc_mask].mean(axis=0) if np.any(ai_doc_mask) else np.zeros(n_clusters)
    non_ai_doc_vec = (
        doc_profiles[non_ai_doc_mask].mean(axis=0)
        if np.any(non_ai_doc_mask)
        else np.zeros(n_clusters)
    )

    cluster_baselines: Dict[str, List[float]] = {}
    cluster_ai_shares: Dict[str, List[float]] = {}
    cluster_gaps_pp: Dict[str, List[float]] = {}
    lens_baselines: Dict[str, List[float]] = {}
    lens_ai_shares: Dict[str, List[float]] = {}
    lens_gaps_pp: Dict[str, List[float]] = {}

    w_mat = np.asarray(soft_weights_mat, dtype=float)

    for b_name in baselines:
        if b_name == "technology_weighted":
            base_map = technology_weighted_baseline(prom_by_tech, exclude=ai_label, clusters=clusters)
            base_vec = np.array([base_map[c] for c in clusters], dtype=float)
            ai_vec = ai_phrase_vec
        elif b_name == "pooled":
            base_map = pooled_baseline(tech_counts, exclude=ai_label, clusters=clusters)
            base_vec = np.array([base_map[c] for c in clusters], dtype=float)
            ai_vec = ai_phrase_vec
        elif b_name == "document_weighted":
            base_vec = non_ai_doc_vec
            ai_vec = ai_doc_vec
        else:
            raise ValueError(
                f"Unsupported baseline {b_name!r}; expected one of "
                "'technology_weighted', 'pooled', or 'document_weighted'."
            )

        gap_map = gaps_pp(
            {c: float(ai_vec[c]) for c in clusters},
            {c: float(base_vec[c]) for c in clusters},
            clusters,
        )
        cluster_baselines[b_name] = [float(v) for v in base_vec.tolist()]
        cluster_ai_shares[b_name] = [float(v) for v in ai_vec.tolist()]
        cluster_gaps_pp[b_name] = [float(gap_map[c]) for c in clusters]

        if w_mat.ndim == 2 and w_mat.shape[0] == n_clusters and w_mat.shape[1] == len(lens_names):
            ai_lens = ai_vec @ w_mat
            base_lens = base_vec @ w_mat
            lens_ai_shares[b_name] = [float(v) for v in ai_lens.tolist()]
            lens_baselines[b_name] = [float(v) for v in base_lens.tolist()]
            lens_gaps_pp[b_name] = [float(100.0 * (a - b)) for a, b in zip(ai_lens.tolist(), base_lens.tolist())]
        else:
            lens_ai_shares[b_name] = []
            lens_baselines[b_name] = []
            lens_gaps_pp[b_name] = []

    return {
        "kind": kind,
        "ai_label": ai_label,
        "baselines": list(baselines),
        "n_clusters": int(n_clusters),
        "lens_names": [str(n) for n in lens_names],
        "n_ai_reports": int(ai_doc_mask.sum()),
        "n_non_ai_reports": int(non_ai_doc_mask.sum()),
        "cluster_ai_shares": cluster_ai_shares,
        "cluster_baselines": cluster_baselines,
        "cluster_gaps_pp": cluster_gaps_pp,
        "lens_ai_shares": lens_ai_shares,
        "lens_baselines": lens_baselines,
        "lens_gaps_pp": lens_gaps_pp,
    }


def _comparison_rows(kind: str, comparisons: Any) -> List[Dict[str, Any]]:
    """One row per lens with its technology-weighted gap in each comparison."""
    if not isinstance(comparisons, Mapping) or PRIMARY_COMPARISON not in comparisons:
        return []
    rows = []
    for j, lens in enumerate(comparisons[PRIMARY_COMPARISON].get("lens_names") or []):
        row: Dict[str, Any] = {"kind": kind, "lens": str(lens)}
        for name in COMPARISONS:
            fp = comparisons.get(name) or {}
            gaps = fp.get("lens_gaps_pp") or {}
            values = gaps.get("technology_weighted") or next(iter(gaps.values()), [])
            row[name] = round(float(values[j]), 2) if j < len(values) else None
        rows.append(row)
    return sorted(rows, key=lambda r: -(r[PRIMARY_COMPARISON] or 0.0))


def _lens_diverging_figure(
    concern_fp: Mapping[str, Any],
    benefit_fp: Mapping[str, Any],
) -> Dict[str, Any]:
    traces: List[Dict[str, Any]] = []
    baseline_styles = [
        ("technology_weighted", "Technology-weighted", "#2b6cb0"),
        ("pooled", "Pooled phrases", "#dd6b20"),
        ("document_weighted", "Document-weighted", "#2f855a"),
    ]
    for idx, (title, fp) in enumerate((("Concerns", concern_fp), ("Benefits", benefit_fp))):
        names = list(fp.get("lens_names") or [])
        gaps_by_b = fp.get("lens_gaps_pp") or {}
        if not names or not gaps_by_b:
            continue
        primary = gaps_by_b.get("technology_weighted") or next(iter(gaps_by_b.values()), [])
        if len(primary) != len(names):
            continue
        order = np.argsort(np.asarray(primary, dtype=float))
        ordered_names = [names[i] for i in order]
        axis_kw = {} if idx == 0 else {"xaxis": "x2", "yaxis": "y2"}
        for b_key, b_label, color in baseline_styles:
            vals = gaps_by_b.get(b_key)
            if not vals or len(vals) != len(names):
                continue
            traces.append(
                {
                    "type": "bar",
                    "orientation": "h",
                    "name": b_label,
                    "y": ordered_names,
                    "x": [round(float(vals[i]), 2) for i in order],
                    "marker": {"color": color},
                    "showlegend": idx == 0,
                    **axis_kw,
                }
            )

    return {
        "data": traces,
        "layout": {
            "title": {"text": "Framing-lens prominence gaps: AI minus non-AI (percentage points)"},
            "barmode": "group",
            "xaxis": {"domain": [0.0, 0.44], "title": {"text": "Concern lens gap (pp)"}, "zeroline": True},
            "yaxis": {"automargin": True},
            "xaxis2": {"domain": [0.56, 1.0], "title": {"text": "Benefit lens gap (pp)"}, "zeroline": True},
            "yaxis2": {"anchor": "x2", "automargin": True},
            "legend": {"orientation": "h", "y": -0.18},
            "height": 520,
            "margin": {"t": 60, "b": 70, "l": 190},
        },
    }


def _cluster_diverging_figure(
    concern_rows: Sequence[Mapping[str, Any]],
    benefit_rows: Sequence[Mapping[str, Any]],
    *,
    n_extremes: int = 8,
) -> Dict[str, Any]:
    traces: List[Dict[str, Any]] = []
    for idx, (title, rows) in enumerate((("Concerns", concern_rows), ("Benefits", benefit_rows))):
        if not rows:
            continue
        if len(rows) <= 2 * n_extremes:
            picked = list(rows)
        else:
            picked = list(rows[:n_extremes]) + list(rows[-n_extremes:])
        picked_sorted = sorted(picked, key=lambda r: float(r["tech_weighted_gap_pp"]))
        ys = [str(r["label"])[:44] for r in picked_sorted]
        xs = [float(r["tech_weighted_gap_pp"]) for r in picked_sorted]
        colors = ["#c53030" if x < 0 else "#2b6cb0" for x in xs]
        axis_kw = {} if idx == 0 else {"xaxis": "x2", "yaxis": "y2"}
        traces.append(
            {
                "type": "bar",
                "orientation": "h",
                "name": f"{title} (tech-weighted)",
                "y": ys,
                "x": xs,
                "marker": {"color": colors},
                "showlegend": False,
                **axis_kw,
            }
        )

    return {
        "data": traces,
        "layout": {
            "title": {
                "text": "Most AI-over-indexed and AI-under-indexed clusters (technology-weighted gap, pp)"
            },
            "xaxis": {"domain": [0.0, 0.44], "title": {"text": "Concern cluster gap (pp)"}, "zeroline": True},
            "yaxis": {"automargin": True},
            "xaxis2": {"domain": [0.56, 1.0], "title": {"text": "Benefit cluster gap (pp)"}, "zeroline": True},
            "yaxis2": {"anchor": "x2", "automargin": True},
            "height": 560,
            "margin": {"t": 60, "b": 55, "l": 220},
        },
    }


@candidate(
    "compute_ai_fingerprint",
    Spec(
        inputs={
            "doc_ids": "sequence",
            "technologies": "sequence",
            "kinds": "sequence",
            "cluster_ids": "sequence",
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "concern_lens_names": "any",
            "benefit_lens_names": "any",
            "concern_soft_weights": "any",
            "benefit_soft_weights": "any",
            "baselines": "str",
            "ai_label": "str",
            "lens_run": "int",
            "sigma2_rule": "str",
            "soft_weight_arms": "any",
            "concern_lens_headline": "any",
            "benefit_lens_headline": "any",
            "concern_lens_runs": "any",
            "benefit_lens_runs": "any",
            "lens_arm_names": "any",
            "data_label": "str",
            "comparison_excluded_technologies": "str",
        },
        outputs={
            "concern_fingerprint": "mapping",
            "benefit_fingerprint": "mapping",
            "concern_comparisons": "mapping",
            "benefit_comparisons": "mapping",
            "fingerprint_parameters_used": "mapping",
        },
        effect="pure",
    ),
    note="Write-up §5.2: AI vs non-AI cluster and lens prominence gaps across weighting baselines and lens arms.",
)
def compute_ai_fingerprint(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    concern_labels: Sequence[Any],
    benefit_labels: Sequence[Any],
    concern_lens_names: Any = None,
    benefit_lens_names: Any = None,
    concern_soft_weights: Any = None,
    benefit_soft_weights: Any = None,
    baselines: str = "technology_weighted,pooled,document_weighted",
    ai_label: str = "AI",
    lens_run: int = 0,
    sigma2_rule: str = "constrained",
    soft_weight_arms: Any = None,
    concern_lens_headline: Any = None,
    benefit_lens_headline: Any = None,
    concern_lens_runs: Any = None,
    benefit_lens_runs: Any = None,
    lens_arm_names: Any = None,
    data_label: str = "",
    comparison_excluded_technologies: str = "",
) -> Dict[str, Any]:
    """Compute AI vs non-AI percentage-point gaps at cluster and framing-lens levels.

    ``*_comparisons`` holds one fingerprint per comparison group (CIP-0005):
    all other domains, those without ``data_label``, and ``data_label`` only.
    ``*_fingerprint`` is the first, the primary comparison. Without a
    ``data_label`` only the primary comparison is made.
    """
    if (
        is_missing_scalar(doc_ids)
        or is_missing_scalar(technologies)
        or is_missing_scalar(kinds)
        or len(doc_ids) == 0
    ):
        raise ValueError(
            "compute_ai_fingerprint requires doc_ids, technologies, and kinds "
            "from _data/corpus/codebook.parquet (run Fit k-means by kind and Save on 03_cluster first)."
        )
    if (
        is_missing_scalar(cluster_ids)
        or is_missing_scalar(concern_labels)
        or is_missing_scalar(benefit_labels)
        or len(cluster_ids) == 0
    ):
        raise ValueError(
            "compute_ai_fingerprint requires cluster_ids, concern_labels, and "
            "benefit_labels from _data/corpus/codebook.parquet (run 03_cluster and Save)."
        )

    arms_map = soft_weight_arms if isinstance(soft_weight_arms, Mapping) else None
    has_fallback = (
        not is_missing_scalar(concern_soft_weights)
        and not is_missing_scalar(benefit_soft_weights)
        and not is_missing_scalar(concern_lens_names)
        and not is_missing_scalar(benefit_lens_names)
        and len(concern_lens_names) > 0
        and len(benefit_lens_names) > 0
    )
    if arms_map is None and not has_fallback:
        raise ValueError(
            "compute_ai_fingerprint requires framing lenses and PPCA soft weights "
            "from _data/corpus/lenses.yml; run Group clusters into lenses (LLM), "
            "Fit PPCA soft weights & σ² curve, and Save on 04_grain first."
        )

    resolved_run = 0 if is_missing_scalar(lens_run) else int(lens_run)
    resolved_rule = clean_str(sigma2_rule, "constrained")
    parsed_baselines = _parse_baselines(baselines)
    target_ai = clean_str(ai_label, "AI")

    arm_names_map = lens_arm_names if isinstance(lens_arm_names, Mapping) else None
    c_names, c_w = select_lens_arm(
        "concern",
        lens_run=resolved_run,
        sigma2_rule=resolved_rule,
        soft_weight_arms=arms_map,
        lens_headline=concern_lens_headline if isinstance(concern_lens_headline, Mapping) else None,
        lens_runs=concern_lens_runs if not is_missing_scalar(concern_lens_runs) else None,
        lens_arm_names=arm_names_map,
        fallback_names=concern_lens_names if has_fallback else None,
        fallback_weights=as_matrix(concern_soft_weights) if has_fallback else None,
    )
    b_names, b_w = select_lens_arm(
        "benefit",
        lens_run=resolved_run,
        sigma2_rule=resolved_rule,
        soft_weight_arms=arms_map,
        lens_headline=benefit_lens_headline if isinstance(benefit_lens_headline, Mapping) else None,
        lens_runs=benefit_lens_runs if not is_missing_scalar(benefit_lens_runs) else None,
        lens_arm_names=arm_names_map,
        fallback_names=benefit_lens_names if has_fallback else None,
        fallback_weights=as_matrix(benefit_soft_weights) if has_fallback else None,
    )

    excluded = parse_labels(comparison_excluded_technologies)
    technologies, doc_ids, kinds, cluster_ids = compared_records(
        technologies, excluded, doc_ids, kinds, cluster_ids
    )
    groups = comparison_groups(
        technologies, ai_label=target_ai, data_label=clean_str(data_label, "")
    )

    def fingerprints(kind: str, n_clusters: int, names: Sequence[str], w: np.ndarray) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for comparison, others in groups.items():
            in_group = {target_ai, *others}
            rows = [
                r for r in zip(doc_ids, technologies, kinds, cluster_ids) if str(r[1]) in in_group
            ]
            out[comparison] = {
                "comparison": comparison,
                "compared_with": list(others),
                **_fingerprint_for_kind(
                    *zip(*rows),
                    kind=kind,
                    n_clusters=n_clusters,
                    lens_names=names,
                    soft_weights_mat=w,
                    baselines=parsed_baselines,
                    ai_label=target_ai,
                ),
            }
        return out

    concern = fingerprints("concern", len(concern_labels), c_names, c_w)
    benefit = fingerprints("benefit", len(benefit_labels), b_names, b_w)
    return {
        "concern_fingerprint": concern[PRIMARY_COMPARISON],
        "benefit_fingerprint": benefit[PRIMARY_COMPARISON],
        "concern_comparisons": concern,
        "benefit_comparisons": benefit,
        "fingerprint_parameters_used": {
            "baselines": parsed_baselines,
            "ai_label": target_ai,
            "data_label": clean_str(data_label, ""),
            "lens_run": resolved_run,
            "sigma2_rule": resolved_rule,
            "comparisons": list(groups),
            **roster_summary(doc_ids, technologies, excluded),
        },
    }


@candidate(
    "ai_fingerprint_views",
    Spec(
        inputs={
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "concern_sizes": "any",
            "benefit_sizes": "any",
            "concern_fingerprint": "mapping",
            "benefit_fingerprint": "mapping",
            "concern_comparisons": "any",
            "benefit_comparisons": "any",
        },
        outputs={
            "comparison_lens_gap_table": "sequence",
            "concern_lens_gap_table": "sequence",
            "benefit_lens_gap_table": "sequence",
            "concern_cluster_gap_table": "sequence",
            "benefit_cluster_gap_table": "sequence",
            "lens_fingerprint_spec": "mapping",
            "cluster_fingerprint_spec": "mapping",
        },
        effect="pure",
    ),
    note="Page-ready AI vs non-AI gap tables and diverging bar Plotly specs for 07_fingerprint.",
)
def ai_fingerprint_views(
    concern_labels: Sequence[Any] = (),
    benefit_labels: Sequence[Any] = (),
    concern_sizes: Any = None,
    benefit_sizes: Any = None,
    concern_fingerprint: Mapping[str, Any] = None,  # type: ignore[assignment]
    benefit_fingerprint: Mapping[str, Any] = None,  # type: ignore[assignment]
    concern_comparisons: Any = None,
    benefit_comparisons: Any = None,
) -> Dict[str, Any]:
    """Build Liquid lens/cluster gap tables and diverging bar figures."""
    c_fp = dict(concern_fingerprint) if isinstance(concern_fingerprint, Mapping) else {}
    b_fp = dict(benefit_fingerprint) if isinstance(benefit_fingerprint, Mapping) else {}
    if not c_fp or not b_fp:
        return {
            "comparison_lens_gap_table": [],
            "concern_lens_gap_table": [],
            "benefit_lens_gap_table": [],
            "concern_cluster_gap_table": [],
            "benefit_cluster_gap_table": [],
            "lens_fingerprint_spec": {},
            "cluster_fingerprint_spec": {},
        }

    def _primary_baseline_key(fp: Mapping[str, Any]) -> str:
        bs = [str(b) for b in (fp.get("baselines") or []) if str(b).strip()]
        if "technology_weighted" in bs or not bs:
            return "technology_weighted"
        return bs[0]

    def build_lens_table(fp: Mapping[str, Any]) -> List[Dict[str, Any]]:
        names = list(fp.get("lens_names") or [])
        primary_b = _primary_baseline_key(fp)
        ai_sh = (fp.get("lens_ai_shares") or {}).get(primary_b) or []
        base_tw = (fp.get("lens_baselines") or {}).get(primary_b) or []
        gaps = fp.get("lens_gaps_pp") or {}
        g_tw = gaps.get("technology_weighted") or [0.0] * len(names)
        g_pool = gaps.get("pooled") or [0.0] * len(names)
        g_doc = gaps.get("document_weighted") or [0.0] * len(names)
        g_sort = gaps.get(primary_b) or g_tw

        rows: List[Dict[str, Any]] = []
        for j, name in enumerate(names):
            tw = float(g_tw[j]) if j < len(g_tw) else 0.0
            pl = float(g_pool[j]) if j < len(g_pool) else 0.0
            dc = float(g_doc[j]) if j < len(g_doc) else 0.0
            sr = float(g_sort[j]) if j < len(g_sort) else 0.0
            rows.append(
                {
                    "lens": str(name),
                    "ai_pct": round(100.0 * float(ai_sh[j]), 1) if j < len(ai_sh) else 0.0,
                    "non_ai_tw_pct": round(100.0 * float(base_tw[j]), 1) if j < len(base_tw) else 0.0,
                    "tech_weighted_gap_pp": round(tw, 2),
                    "pooled_gap_pp": round(pl, 2),
                    "doc_weighted_gap_pp": round(dc, 2),
                    "direction": "AI over-indexed" if sr >= 0.0 else "AI under-indexed",
                }
            )
        rows.sort(
            key=lambda r: -(
                r["tech_weighted_gap_pp"]
                if primary_b == "technology_weighted"
                else r["pooled_gap_pp"]
                if primary_b == "pooled"
                else r["doc_weighted_gap_pp"]
            )
        )
        return rows

    def build_cluster_table(
        fp: Mapping[str, Any],
        raw_labels: Sequence[Any],
        raw_sizes: Any,
    ) -> List[Dict[str, Any]]:
        n_k = int(fp.get("n_clusters", len(raw_labels)))
        sizes = (
            [int(s) for s in list(raw_sizes)]
            if isinstance(raw_sizes, (Sequence, np.ndarray)) and not is_missing_scalar(raw_sizes)
            else [0] * n_k
        )
        primary_b = _primary_baseline_key(fp)
        ai_sh = (fp.get("cluster_ai_shares") or {}).get(primary_b) or [0.0] * n_k
        base_tw = (fp.get("cluster_baselines") or {}).get(primary_b) or [0.0] * n_k
        gaps = fp.get("cluster_gaps_pp") or {}
        g_tw = gaps.get("technology_weighted") or [0.0] * n_k
        g_pool = gaps.get("pooled") or [0.0] * n_k
        g_doc = gaps.get("document_weighted") or [0.0] * n_k

        rows: List[Dict[str, Any]] = []
        for cid in range(n_k):
            tw = float(g_tw[cid]) if cid < len(g_tw) else 0.0
            rows.append(
                {
                    "cluster_id": int(cid),
                    "label": _label_text(raw_labels[cid] if cid < len(raw_labels) else None, cid),
                    "n_phrases": int(sizes[cid]) if cid < len(sizes) else 0,
                    "ai_pct": round(100.0 * float(ai_sh[cid]), 2) if cid < len(ai_sh) else 0.0,
                    "non_ai_tw_pct": round(100.0 * float(base_tw[cid]), 2) if cid < len(base_tw) else 0.0,
                    "tech_weighted_gap_pp": round(tw, 2),
                    "pooled_gap_pp": round(float(g_pool[cid]), 2) if cid < len(g_pool) else 0.0,
                    "doc_weighted_gap_pp": round(float(g_doc[cid]), 2) if cid < len(g_doc) else 0.0,
                }
            )
        rows.sort(
            key=lambda r: -(
                r["tech_weighted_gap_pp"]
                if primary_b == "technology_weighted"
                else r["pooled_gap_pp"]
                if primary_b == "pooled"
                else r["doc_weighted_gap_pp"]
            )
        )
        return rows

    c_lens_rows = build_lens_table(c_fp)
    b_lens_rows = build_lens_table(b_fp)
    c_clust_rows = build_cluster_table(c_fp, concern_labels, concern_sizes)
    b_clust_rows = build_cluster_table(b_fp, benefit_labels, benefit_sizes)

    return {
        "comparison_lens_gap_table": _comparison_rows("concern", concern_comparisons)
        + _comparison_rows("benefit", benefit_comparisons),
        "concern_lens_gap_table": c_lens_rows,
        "benefit_lens_gap_table": b_lens_rows,
        "concern_cluster_gap_table": c_clust_rows,
        "benefit_cluster_gap_table": b_clust_rows,
        "lens_fingerprint_spec": _lens_diverging_figure(c_fp, b_fp),
        "cluster_fingerprint_spec": _cluster_diverging_figure(c_clust_rows, b_clust_rows),
    }
