"""Page rows for the 04_grain lens view."""

from __future__ import annotations

from pathlib import Path

import yaml

from analysis.lens_view import lens_view_rows

ROOT = Path(__file__).resolve().parents[1]

CURVE = [
    {"sigma2": 0.01, "mean_eff_support": 1.0, "mean_emd": 0.3},
    {"sigma2": 0.1, "mean_eff_support": 0.8, "mean_emd": 0.1},
    {"sigma2": 1.0, "mean_eff_support": 1.9, "mean_emd": 0.2},
]


def _summary():
    headline = {
        "Lens A": {"description": "first", "cluster_ids": [0, 1]},
        "Lens B": {"description": "second", "cluster_ids": [2]},
    }
    per_kind = lambda value: {"concern": value, "benefit": value}  # noqa: E731
    return {
        "stub_llm": True, "model": "m", "n_phrases": 30, "n_clusters": 3, "seed": 1,
        "headline": per_kind(headline),
        "runs": per_kind([headline, headline]),
        "stability": per_kind({"mean_jaccard": 0.75, "n_lenses": [2, 3],
                               "pairs": [{"run_a": 0, "run_b": 1, "jaccard": 0.75}]}),
        "sigma2_selected": per_kind({"constrained": 0.1, "hard": 0.01}),
        "sigma2_curve": per_kind(CURVE),
    }


def _clusters():
    return [{"kind": kind, "cluster_id": cid, "label": f"{kind} c{cid}", "size": 10 * (cid + 1)}
            for kind in ("concern", "benefit") for cid in range(3)]


def _soft():
    weights = {(0, "Lens A"): 0.9, (0, "Lens B"): 0.1, (1, "Lens A"): 0.6,
               (1, "Lens B"): 0.4, (2, "Lens A"): 0.2, (2, "Lens B"): 0.8}
    return [{"kind": kind, "run": 0, "rule": "constrained", "cluster_id": cid,
             "lens": lens, "weight": w}
            for kind in ("concern", "benefit") for (cid, lens), w in weights.items()]


def test_rows_summarise_lenses_and_sigma2():
    rows = lens_view_rows(_summary(), _clusters(), _soft(), top=2)
    assert [r["kind"] for r in rows] == ["concern", "benefit"]
    concern = rows[0]
    lens_a, lens_b = concern["headline_lenses"]
    assert (lens_a["n_clusters"], lens_a["n_phrases"]) == (2, 30)
    assert lens_a["members"] == "concern c0; concern c1"
    assert lens_a["soft_top"] == "concern c0 (0.90); concern c1 (0.60)"
    assert lens_b["soft_top"] == "concern c2 (0.80); concern c1 (0.40)"
    assert concern["n_lens_runs"] == 2 and concern["mean_jaccard"] == 0.75
    rules = {r["rule"]: r for r in concern["sigma2_rules"]}
    assert rules["constrained"]["eff_support"] == 0.8
    assert rules["hard"]["sigma2_label"] == "0.01"


def test_sigma2_spec_is_plotly_and_marks_selections():
    spec = lens_view_rows(_summary(), _clusters(), _soft())[0]["sigma2_spec"]
    assert [trace["x"] for trace in spec["data"]] == [[0.01, 0.1, 1.0]] * 2
    band, *lines = spec["layout"]["shapes"]
    assert (band["y0"], band["y1"]) == (0.2 * 2.5, 0.6 * 2.5)
    assert sorted(line["x0"] for line in lines) == [0.01, 0.1]


def test_rows_are_yaml_safe():
    rows = lens_view_rows(_summary(), _clusters(), _soft())
    assert yaml.safe_load(yaml.safe_dump(rows, allow_unicode=True)) == rows


def test_cluster_and_grain_pages_wire_top_level_populate_buttons():
    cluster_text = (ROOT / "03_cluster.md").read_text()
    assert "codebook.parquet" in cluster_text
    for required in ("PopulateButton", "kmeans_by_kind", "llm_label_clusters"):
        assert required in cluster_text, required

    grain_text = (ROOT / "04_grain.md").read_text()
    assert "codebook.parquet" in grain_text
    assert "lenses.yml" in grain_text
    for required in (
        "PopulateButton",
        "llm_group_lenses",
        "ppca_lens_soft_weights",
        "lens_grain_views",
    ):
        assert required in grain_text, required
    for removed in ("lens_view.yml", "subject_grain", "mppca"):
        assert removed not in grain_text, removed

