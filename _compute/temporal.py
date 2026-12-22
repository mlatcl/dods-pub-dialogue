"""Candidates: AI temporal dynamics across windows and ChatGPT split (write-up §5.2)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from _compute.clusters import as_matrix
from analysis.emd import cosine_ground_cost, emd_distance_matrix, permanova, permdisp
from analysis.temporal import assign_window, normalised_entropy, parse_windows


def _clean_int(value: Any, default: int) -> int:
    if is_missing_scalar(value):
        return default
    return int(value)


def _label_text(entry: Any, fallback_id: int) -> str:
    if isinstance(entry, Mapping):
        text = str(entry.get("label", "")).strip()
        return text or f"Cluster {fallback_id}"
    if is_missing_scalar(entry):
        return f"Cluster {fallback_id}"
    text = str(entry).strip()
    return text or f"Cluster {fallback_id}"


def _temporal_for_kind(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    years: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    *,
    kind: str,
    centroids: np.ndarray,
    windows_spec: str,
    chatgpt_spec: str,
    top_n_clusters: int,
    n_permutations: int,
    seed: int,
    ai_label: str = "AI",
) -> Dict[str, Any]:
    n_clusters = int(centroids.shape[0])
    windows = parse_windows(windows_spec)
    split_windows = parse_windows(chatgpt_spec)
    window_labels = [w[2] for w in windows]
    split_labels = [w[2] for w in split_windows]

    ai_doc_years: Dict[str, int] = {}
    for d, t, y in zip(doc_ids, technologies, years):
        if str(t) != ai_label:
            continue
        ds = str(d)
        if ds not in ai_doc_years and not is_missing_scalar(y):
            ai_doc_years[ds] = int(y)

    ai_docs = sorted(ai_doc_years.keys(), key=lambda d: (ai_doc_years[d], d))
    d_idx = {d: i for i, d in enumerate(ai_docs)}
    doc_counts = np.zeros((len(ai_docs), n_clusters), dtype=float)
    for d, t, k_raw, cid_raw in zip(doc_ids, technologies, kinds, cluster_ids):
        if str(t) != ai_label or str(k_raw) != kind:
            continue
        ds = str(d)
        if ds not in d_idx:
            continue
        cid = int(cid_raw)
        if 0 <= cid < n_clusters:
            doc_counts[d_idx[ds], cid] += 1.0

    # Window-pooled counts and entropies
    window_summaries: List[Dict[str, Any]] = []
    window_shares: Dict[str, List[float]] = {}
    for lo, hi, w_label in windows:
        mask = np.array(
            [assign_window(ai_doc_years[d], windows) == w_label for d in ai_docs],
            dtype=bool,
        )
        pooled = doc_counts[mask].sum(axis=0) if np.any(mask) else np.zeros(n_clusters)
        total = float(pooled.sum())
        shares = (pooled / total) if total > 0.0 else np.zeros(n_clusters)
        window_shares[w_label] = [float(v) for v in shares.tolist()]
        pos = shares[shares > 0.0]
        h_kw = normalised_entropy(shares.tolist())
        h_fixed = (
            float(-(pos * np.log(pos)).sum() / np.log(n_clusters))
            if pos.size > 0 and n_clusters > 1
            else 0.0
        )
        window_summaries.append(
            {
                "window": w_label,
                "year_start": int(lo),
                "year_end": int(hi),
                "n_reports": int(np.sum(mask & (doc_counts.sum(axis=1) > 0))),
                "n_phrases": int(round(total)),
                "k_represented": int(pos.size),
                "normalised_entropy_kw": float(h_kw),
                "normalised_entropy_fixed_k": float(h_fixed),
            }
        )

    split_shares: Dict[str, List[float]] = {}
    for _, _, s_label in split_windows:
        mask = np.array(
            [assign_window(ai_doc_years[d], split_windows) == s_label for d in ai_docs],
            dtype=bool,
        )
        pooled = doc_counts[mask].sum(axis=0) if np.any(mask) else np.zeros(n_clusters)
        total = float(pooled.sum())
        shares = (pooled / total) if total > 0.0 else np.zeros(n_clusters)
        split_shares[s_label] = [float(v) for v in shares.tolist()]

    # Overall AI cluster ranking
    total_ai = doc_counts.sum(axis=0)
    grand_total = float(total_ai.sum())
    overall_shares = (total_ai / grand_total) if grand_total > 0.0 else np.zeros(n_clusters)
    top_ids = [int(i) for i in np.argsort(-overall_shares)[: max(1, int(top_n_clusters))]]

    # Report-level EMD across AI reports with >=1 phrase of this kind
    active_mask = doc_counts.sum(axis=1) > 0
    active_docs = [d for d, keep in zip(ai_docs, active_mask.tolist()) if keep]
    active_counts = doc_counts[active_mask]
    ground = cosine_ground_cost(centroids)
    emd_mat = emd_distance_matrix(active_counts, ground)

    win_groups_raw = [assign_window(ai_doc_years[d], windows) for d in active_docs]
    win_keep = [i for i, g in enumerate(win_groups_raw) if g is not None]
    if len(win_keep) >= 3 and len({win_groups_raw[i] for i in win_keep}) >= 2:
        sub_d = emd_mat[np.ix_(win_keep, win_keep)]
        sub_g = [str(win_groups_raw[i]) for i in win_keep]
        perm_windows = permanova(sub_d, sub_g, n_permutations=n_permutations, seed=seed)
        disp_windows = permdisp(sub_d, sub_g, n_permutations=n_permutations, seed=seed + 10)
    else:
        perm_windows = {}
        disp_windows = {}

    split_groups_raw = [assign_window(ai_doc_years[d], split_windows) for d in active_docs]
    split_keep = [i for i, g in enumerate(split_groups_raw) if g is not None]
    if len(split_keep) >= 3 and len({split_groups_raw[i] for i in split_keep}) >= 2:
        sub_d2 = emd_mat[np.ix_(split_keep, split_keep)]
        sub_g2 = [str(split_groups_raw[i]) for i in split_keep]
        perm_split = permanova(sub_d2, sub_g2, n_permutations=n_permutations, seed=seed + 20)
        disp_split = permdisp(sub_d2, sub_g2, n_permutations=n_permutations, seed=seed + 30)
    else:
        perm_split = {}
        disp_split = {}

    # Mean within-window vs between-window EMD
    within_vals: List[float] = []
    between_vals: List[float] = []
    for idx_a, i in enumerate(win_keep):
        for idx_b in range(idx_a + 1, len(win_keep)):
            j = win_keep[idx_b]
            val = float(emd_mat[i, j])
            if win_groups_raw[i] == win_groups_raw[j]:
                within_vals.append(val)
            else:
                between_vals.append(val)

    return {
        "kind": kind,
        "ai_label": ai_label,
        "n_ai_reports": len(active_docs),
        "window_labels": window_labels,
        "split_labels": split_labels,
        "window_summaries": window_summaries,
        "window_shares": window_shares,
        "split_shares": split_shares,
        "overall_shares": [float(v) for v in overall_shares.tolist()],
        "top_cluster_ids": top_ids,
        "permanova_windows": perm_windows,
        "permdisp_windows": disp_windows,
        "permanova_chatgpt_split": perm_split,
        "permdisp_chatgpt_split": disp_split,
        "mean_within_window_emd": float(np.mean(within_vals)) if within_vals else None,
        "mean_between_window_emd": float(np.mean(between_vals)) if between_vals else None,
    }


def _trajectory_figure(
    title: str,
    rows: Sequence[Mapping[str, Any]],
    window_labels: Sequence[str],
) -> Dict[str, Any]:
    traces: List[Dict[str, Any]] = []
    palette = [
        "#2b6cb0",
        "#dd6b20",
        "#2f855a",
        "#c53030",
        "#805ad5",
        "#319795",
        "#d69e2e",
        "#b83280",
        "#4a5568",
        "#38a169",
    ]
    for idx, r in enumerate(rows):
        ys = [float(r.get("window_pcts", {}).get(w, 0.0)) for w in window_labels]
        traces.append(
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": f"C{r['cluster_id']}: {str(r['label'])[:32]}",
                "x": list(window_labels),
                "y": ys,
                "line": {"width": 2.4, "color": palette[idx % len(palette)]},
                "marker": {"size": 8},
            }
        )
    return {
        "data": traces,
        "layout": {
            "title": {"text": title},
            "xaxis": {"title": {"text": "Publication window"}},
            "yaxis": {"title": {"text": "Share of AI phrases in window (%)"}, "rangemode": "tozero"},
            "legend": {"orientation": "v"},
            "height": 440,
            "margin": {"t": 55, "b": 55, "l": 60, "r": 20},
        },
    }


def _entropy_figure(
    c_temp: Mapping[str, Any],
    b_temp: Mapping[str, Any],
) -> Dict[str, Any]:
    c_rows = list(c_temp.get("window_summaries") or [])
    b_rows = list(b_temp.get("window_summaries") or [])
    c_x = [str(r["window"]) for r in c_rows]
    b_x = [str(r["window"]) for r in b_rows]
    return {
        "data": [
            {
                "type": "bar",
                "name": "Concerns (H / ln K_w)",
                "x": c_x,
                "y": [round(float(r["normalised_entropy_kw"]), 4) for r in c_rows],
                "marker": {"color": "#c53030"},
            },
            {
                "type": "bar",
                "name": "Benefits (H / ln K_w)",
                "x": b_x,
                "y": [round(float(r["normalised_entropy_kw"]), 4) for r in b_rows],
                "marker": {"color": "#2f855a"},
            },
        ],
        "layout": {
            "title": {"text": "Normalised Shannon entropy of AI cluster shares across windows"},
            "barmode": "group",
            "xaxis": {"title": {"text": "Publication window"}},
            "yaxis": {"title": {"text": "Normalised entropy (0–1)"}, "range": [0.0, 1.05]},
            "legend": {"orientation": "h", "y": -0.2},
            "height": 380,
            "margin": {"t": 55, "b": 70},
        },
    }


@candidate(
    "compute_temporal_dynamics",
    Spec(
        inputs={
            "doc_ids": "sequence",
            "technologies": "sequence",
            "years": "sequence",
            "kinds": "sequence",
            "cluster_ids": "sequence",
            "concern_centroids": "array",
            "benefit_centroids": "array",
            "windows": "str",
            "chatgpt_split": "str",
            "top_n_clusters": "int",
            "permanova_permutations": "int",
            "seed": "int",
        },
        outputs={
            "concern_temporal": "mapping",
            "benefit_temporal": "mapping",
            "temporal_parameters_used": "mapping",
        },
        effect="pure-seeded",
    ),
    note="Write-up §5.2: AI window entropy, top-cluster trajectories, and temporal EMD PERMANOVA.",
)
def compute_temporal_dynamics(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    years: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    concern_centroids: Any,
    benefit_centroids: Any,
    windows: str = "2017-2020,2021-2023,2024-2026",
    chatgpt_split: str = "2017-2022,2023-2026",
    top_n_clusters: int = 10,
    permanova_permutations: int = 9999,
    seed: int = 0,
) -> Dict[str, Any]:
    """Compute AI temporal entropy, cluster trajectories, and window/ChatGPT PERMANOVA."""
    if (
        is_missing_scalar(doc_ids)
        or is_missing_scalar(technologies)
        or is_missing_scalar(years)
        or is_missing_scalar(kinds)
        or len(doc_ids) == 0
    ):
        raise ValueError(
            "compute_temporal_dynamics requires doc_ids, technologies, years, and kinds "
            "from _data/corpus/codebook.parquet (run Fit k-means by kind and Save on 03_cluster first)."
        )
    if (
        is_missing_scalar(cluster_ids)
        or is_missing_scalar(concern_centroids)
        or is_missing_scalar(benefit_centroids)
        or len(cluster_ids) == 0
    ):
        raise ValueError(
            "compute_temporal_dynamics requires cluster_ids, concern_centroids, and "
            "benefit_centroids from _data/corpus/codebook.parquet (run 03_cluster and Save)."
        )

    w_spec = clean_str(windows, "2017-2020,2021-2023,2024-2026")
    s_spec = clean_str(chatgpt_split, "2017-2022,2023-2026")
    top_n = max(1, _clean_int(top_n_clusters, 10))
    n_perm = max(99, _clean_int(permanova_permutations, 9999))
    rng_seed = _clean_int(seed, 0)

    c_cent = as_matrix(concern_centroids)
    b_cent = as_matrix(benefit_centroids)

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_c = pool.submit(
            _temporal_for_kind,
            doc_ids,
            technologies,
            years,
            kinds,
            cluster_ids,
            kind="concern",
            centroids=c_cent,
            windows_spec=w_spec,
            chatgpt_spec=s_spec,
            top_n_clusters=top_n,
            n_permutations=n_perm,
            seed=rng_seed,
        )
        fut_b = pool.submit(
            _temporal_for_kind,
            doc_ids,
            technologies,
            years,
            kinds,
            cluster_ids,
            kind="benefit",
            centroids=b_cent,
            windows_spec=w_spec,
            chatgpt_spec=s_spec,
            top_n_clusters=top_n,
            n_permutations=n_perm,
            seed=rng_seed + 100,
        )
        c_res = fut_c.result()
        b_res = fut_b.result()

    return {
        "concern_temporal": c_res,
        "benefit_temporal": b_res,
        "temporal_parameters_used": {
            "windows": w_spec,
            "chatgpt_split": s_spec,
            "top_n_clusters": int(top_n),
            "permanova_permutations": int(n_perm),
            "seed": int(rng_seed),
        },
    }


@candidate(
    "temporal_dynamics_views",
    Spec(
        inputs={
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "concern_temporal": "mapping",
            "benefit_temporal": "mapping",
        },
        outputs={
            "temporal_window_table": "sequence",
            "temporal_permanova_table": "sequence",
            "concern_trajectory_table": "sequence",
            "benefit_trajectory_table": "sequence",
            "concern_temporal_spec": "mapping",
            "benefit_temporal_spec": "mapping",
            "temporal_entropy_spec": "mapping",
        },
        effect="pure",
    ),
    note="Page-ready AI temporal tables and Plotly figures for 08_temporal.",
)
def temporal_dynamics_views(
    concern_labels: Sequence[Any] = (),
    benefit_labels: Sequence[Any] = (),
    concern_temporal: Mapping[str, Any] = None,  # type: ignore[assignment]
    benefit_temporal: Mapping[str, Any] = None,  # type: ignore[assignment]
) -> Dict[str, Any]:
    """Build Liquid window/PERMANOVA/trajectory tables and Plotly specs."""
    c_temp = dict(concern_temporal) if isinstance(concern_temporal, Mapping) else {}
    b_temp = dict(benefit_temporal) if isinstance(benefit_temporal, Mapping) else {}
    if not c_temp or not b_temp:
        return {
            "temporal_window_table": [],
            "temporal_permanova_table": [],
            "concern_trajectory_table": [],
            "benefit_trajectory_table": [],
            "concern_temporal_spec": {},
            "benefit_temporal_spec": {},
            "temporal_entropy_spec": {},
        }

    window_rows: List[Dict[str, Any]] = []
    for kind_label, temp in (("Concerns", c_temp), ("Benefits", b_temp)):
        for w in temp.get("window_summaries") or []:
            window_rows.append(
                {
                    "kind": kind_label,
                    "window": str(w["window"]),
                    "n_reports": int(w["n_reports"]),
                    "n_phrases": int(w["n_phrases"]),
                    "k_represented": int(w["k_represented"]),
                    "entropy_kw": round(float(w["normalised_entropy_kw"]), 4),
                    "entropy_fixed_k": round(float(w["normalised_entropy_fixed_k"]), 4),
                }
            )

    perm_rows: List[Dict[str, Any]] = []
    for kind_label, temp in (("Concerns", c_temp), ("Benefits", b_temp)):
        for test_label, p_key, d_key in (
            ("Three windows", "permanova_windows", "permdisp_windows"),
            ("ChatGPT split", "permanova_chatgpt_split", "permdisp_chatgpt_split"),
        ):
            pm = temp.get(p_key) or {}
            pd = temp.get(d_key) or {}
            if not pm:
                continue
            disp_f = pd.get("f_stat")
            disp_p = pd.get("pvalue")
            perm_rows.append(
                {
                    "kind": kind_label,
                    "partition": test_label,
                    "n_reports": int(pm.get("n", 0)),
                    "n_groups": int(pm.get("n_groups", 0)),
                    "r2_pct": round(100.0 * float(pm.get("r2", 0.0)), 2),
                    "pseudo_f": round(float(pm.get("pseudo_f", 0.0)), 3),
                    "p_value": round(float(pm.get("pvalue", 1.0)), 4),
                    "permdisp_f": round(float(disp_f), 3) if disp_f is not None else "—",
                    "permdisp_p": round(float(disp_p), 4) if disp_p is not None else "—",
                }
            )

    def build_traj_rows(temp: Mapping[str, Any], raw_labels: Sequence[Any]) -> List[Dict[str, Any]]:
        w_labels = [str(w) for w in temp.get("window_labels") or []]
        s_labels = [str(s) for s in temp.get("split_labels") or []]
        w_shares = temp.get("window_shares") or {}
        s_shares = temp.get("split_shares") or {}
        overall = temp.get("overall_shares") or []
        out: List[Dict[str, Any]] = []
        for cid in temp.get("top_cluster_ids") or []:
            cid_i = int(cid)
            win_pcts = {
                w: round(100.0 * float((w_shares.get(w) or [0.0] * (cid_i + 1))[cid_i]), 2)
                for w in w_labels
            }
            win_summary = " → ".join(f"{win_pcts[w]:.1f}%" for w in w_labels)
            if len(s_labels) >= 2:
                pre = float((s_shares.get(s_labels[0]) or [0.0] * (cid_i + 1))[cid_i])
                post = float((s_shares.get(s_labels[-1]) or [0.0] * (cid_i + 1))[cid_i])
                delta_pp = round(100.0 * (post - pre), 2)
            else:
                delta_pp = 0.0
            out.append(
                {
                    "cluster_id": cid_i,
                    "label": _label_text(raw_labels[cid_i] if cid_i < len(raw_labels) else None, cid_i),
                    "overall_pct": round(100.0 * float(overall[cid_i]), 2) if cid_i < len(overall) else 0.0,
                    "window_pcts": win_pcts,
                    "window_track": win_summary,
                    "chatgpt_delta_pp": delta_pp,
                }
            )
        return out

    c_traj = build_traj_rows(c_temp, concern_labels)
    b_traj = build_traj_rows(b_temp, benefit_labels)
    c_w_labels = [str(w) for w in c_temp.get("window_labels") or []]
    b_w_labels = [str(w) for w in b_temp.get("window_labels") or []]

    return {
        "temporal_window_table": window_rows,
        "temporal_permanova_table": perm_rows,
        "concern_trajectory_table": c_traj,
        "benefit_trajectory_table": b_traj,
        "concern_temporal_spec": _trajectory_figure(
            "Top AI concern clusters across publication windows",
            c_traj,
            c_w_labels,
        ),
        "benefit_temporal_spec": _trajectory_figure(
            "Top AI benefit clusters across publication windows",
            b_traj,
            b_w_labels,
        ),
        "temporal_entropy_spec": _entropy_figure(c_temp, b_temp),
    }
