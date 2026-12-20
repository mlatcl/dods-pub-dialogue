"""Page-ready rows for the 04_grain view over the lens artefacts.

Builds one row per kind (concern, benefit) from ``lenses.yml``,
``clusters.parquet`` and ``lens_soft_weights.parquet``: the headline lenses
with their member cluster labels and strongest soft members, run stability,
the selected σ² per softness rule, and a Plotly spec of the σ² curve.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Sequence

from analysis.lenses import SIGMA2_RULES, SUPPORT_BAND

KINDS = ("concern", "benefit")


def _cluster_index(clusters: Iterable[Mapping[str, Any]], kind: str) -> Dict[int, Mapping[str, Any]]:
    return {int(c["cluster_id"]): c for c in clusters if c["kind"] == kind}


def _top_soft_members(
    soft: Iterable[Mapping[str, Any]], kind: str, rule: str, labels: Mapping[int, str], top: int,
) -> Dict[str, List[str]]:
    by_lens: Dict[str, List[tuple]] = {}
    for row in soft:
        if row["kind"] == kind and int(row["run"]) == 0 and row["rule"] == rule:
            by_lens.setdefault(row["lens"], []).append((float(row["weight"]), int(row["cluster_id"])))
    return {
        lens: [f"{labels.get(cid, cid)} ({w:.2f})" for w, cid in sorted(pairs, reverse=True)[:top]]
        for lens, pairs in by_lens.items()
    }


def sigma2_figure(curve: Sequence[Mapping[str, float]], selected: Mapping[str, float],
                  n_lenses: float, kind: str) -> Dict[str, Any]:
    """Mean EMD and mean effective support against σ², with the selections marked."""
    rows = sorted(curve, key=lambda r: r["sigma2"])
    x = [r["sigma2"] for r in rows]
    low, high = SUPPORT_BAND[0] * n_lenses, SUPPORT_BAND[1] * n_lenses
    shapes = [{
        "type": "rect", "xref": "paper", "x0": 0, "x1": 1, "yref": "y2", "y0": low, "y1": high,
        "fillcolor": "rgba(46,139,87,0.10)", "line": {"width": 0}, "layer": "below",
    }]
    annotations = []
    for rule, value in selected.items():
        shapes.append({"type": "line", "xref": "x", "x0": value, "x1": value, "yref": "paper",
                       "y0": 0, "y1": 1, "line": {"dash": "dot", "width": 1, "color": "#555"}})
        annotations.append({"x": value, "xref": "x", "y": 1.02, "yref": "paper", "text": rule,
                            "showarrow": False, "textangle": -30, "font": {"size": 10}})
    return {
        "data": [
            {"type": "scatter", "mode": "lines+markers", "name": "mean EMD between runs",
             "x": x, "y": [r["mean_emd"] for r in rows]},
            {"type": "scatter", "mode": "lines+markers", "name": "mean effective support",
             "x": x, "y": [r["mean_eff_support"] for r in rows], "yaxis": "y2"},
        ],
        "layout": {
            "title": {"text": f"{kind.capitalize()} σ² stability curve"},
            "xaxis": {"title": {"text": "σ²"}, "type": "log"},
            "yaxis": {"title": {"text": "mean EMD"}},
            "yaxis2": {"title": {"text": "effective support"}, "overlaying": "y", "side": "right"},
            "shapes": shapes,
            "annotations": annotations,
            "legend": {"orientation": "h", "y": -0.2},
            "margin": {"t": 60},
        },
    }


def lens_view_rows(
    summary: Mapping[str, Any],
    clusters: Sequence[Mapping[str, Any]],
    soft: Sequence[Mapping[str, Any]],
    *,
    top: int = 3,
) -> List[Dict[str, Any]]:
    """One page row per kind summarising the headline lenses, stability and σ² choices."""
    rows = []
    for kind in KINDS:
        index = _cluster_index(clusters, kind)
        labels = {cid: str(c["label"]) for cid, c in index.items()}
        headline = summary["headline"][kind]
        stability = summary["stability"][kind]
        selected = summary["sigma2_selected"][kind]
        curve = summary["sigma2_curve"][kind]
        soft_top = _top_soft_members(soft, kind, "constrained", labels, top)
        support_at = {r["sigma2"]: r["mean_eff_support"] for r in curve}

        lenses = []
        for name, entry in headline.items():
            members = [int(c) for c in entry.get("cluster_ids", [])]
            lenses.append({
                "lens": name,
                "description": entry.get("description", ""),
                "n_clusters": len(members),
                "n_phrases": int(sum(int(index[c]["size"]) for c in members if c in index)),
                "members": "; ".join(labels.get(c, str(c)) for c in members),
                "soft_top": "; ".join(soft_top.get(name, [])),
            })
        run_counts = [int(n) for n in stability.get("n_lenses", [])]
        n_band = sum(run_counts) / len(run_counts) if run_counts else len(lenses)
        rows.append({
            "kind": kind,
            "stub_llm": bool(summary.get("stub_llm", False)),
            "model": summary.get("model", ""),
            "n_phrases": int(summary.get("n_phrases", 0)),
            "n_clusters": int(summary.get("n_clusters", 0)),
            "seed": summary.get("seed"),
            "n_headline_lenses": len(lenses),
            "headline_lenses": lenses,
            "n_lens_runs": len(summary["runs"][kind]),
            "run_lens_counts": run_counts,
            "mean_jaccard": float(stability["mean_jaccard"]),
            "run_pairs": [dict(p) for p in stability.get("pairs", [])],
            "sigma2_rules": [
                {"rule": rule, "sigma2": float(selected[rule]),
                 "sigma2_label": f"{float(selected[rule]):.3g}",
                 "eff_support": float(support_at.get(selected[rule], float("nan")))}
                for rule in SIGMA2_RULES if rule in selected
            ],
            "sigma2_spec": sigma2_figure(curve, selected, n_band, kind),
        })
    return rows
