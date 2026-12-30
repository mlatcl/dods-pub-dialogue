"""CIP-0005: Science and research out of the comparisons, and three AI comparisons."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

from _compute import (
    compute_ai_fingerprint,
    compute_document_emd,
    compute_shared_structure,
    document_distance_views,
    run_corpus_sensitivity,
)
from analysis import gather as g
from analysis.comparison import comparison_groups, compared_mask, distinct_baselines

ROOT = Path(__file__).resolve().parents[1]
DATA = "Data and digital technologies"
SCIENCE = "Science and research"
N_K = 6
ROSTER = {"AI": 4, DATA: 3, "Nuclear": 3, "Drones": 1, SCIENCE: 2}


@pytest.fixture(scope="module")
def corpus() -> dict:
    rng = np.random.default_rng(5)
    rows = [
        (f"{tech}_{i}.pdf", tech, kind, int(rng.integers(N_K)))
        for tech, n in ROSTER.items()
        for i in range(n)
        for kind in ("concern", "benefit")
        for _ in range(12)
    ]
    doc_ids, technologies, kinds, cluster_ids = map(list, zip(*rows))
    return dict(doc_ids=doc_ids, technologies=technologies, kinds=kinds, cluster_ids=cluster_ids)


@pytest.fixture(scope="module")
def without_science(corpus) -> dict:
    keep = [t != SCIENCE for t in corpus["technologies"]]
    return {k: [v for v, ok in zip(col, keep) if ok] for k, col in corpus.items()}


LABELS = dict(
    concern_labels=[f"C{i}" for i in range(N_K)],
    benefit_labels=[f"B{i}" for i in range(N_K)],
)
LENSES = dict(
    concern_lens_names=["L0", "L1"],
    benefit_lens_names=["L0", "L1"],
    concern_soft_weights=np.eye(2)[[0, 0, 0, 1, 1, 1]].tolist(),
    benefit_soft_weights=np.eye(2)[[0, 1, 0, 1, 0, 1]].tolist(),
)


def _centroids() -> dict:
    c = np.random.default_rng(2).normal(size=(N_K, 5)).tolist()
    return dict(concern_centroids=c, benefit_centroids=c)


def _recorded(params: dict) -> tuple:
    return params["n_reports"], params["n_technologies"], params["comparison_excluded_technologies"]


def test_excluding_equals_removing_the_reports_and_empty_changes_nothing(corpus, without_science):
    calls = (
        lambda d, **kw: compute_shared_structure(**d, **LABELS, n_permutations=40, **kw),
        lambda d, **kw: compute_ai_fingerprint(**d, **LABELS, **LENSES, data_label=DATA, **kw),
        lambda d, **kw: run_corpus_sensitivity(
            **d, **_centroids(), n_permutations=19, min_phrases_per_report="5", **kw
        ),
    )
    params = ("shared_parameters_used", "fingerprint_parameters_used", "corpus_sensitivity_parameters_used")
    for call, used in zip(calls, params):
        excluded = call(corpus, comparison_excluded_technologies=SCIENCE)
        removed = call(without_science)
        assert _recorded(excluded.pop(used)) == (11, 4, [SCIENCE])
        assert _recorded(removed.pop(used)) == (11, 4, [])
        assert excluded == removed
        everything = call(corpus, comparison_excluded_technologies="")
        assert _recorded(everything[used]) == (13, 5, [])


def test_distance_keeps_excluded_reports_in_the_map_but_not_the_tests(corpus, without_science):
    kw = dict(years=[2020] * len(corpus["doc_ids"]), **_centroids(), permanova_permutations=19)
    out = compute_document_emd(**corpus, **kw, comparison_excluded_technologies=SCIENCE)
    everything = compute_document_emd(**corpus, **kw)
    removed = compute_document_emd(
        **without_science, **{**kw, "years": [2020] * len(without_science["doc_ids"])}
    )
    assert len(out["doc_roster"]) == 13 and np.shape(out["concern_emd_matrix"]) == (13, 13)
    assert out["concern_emd_matrix"] == everything["concern_emd_matrix"]
    assert out["concern_distance"]["mds"] == everything["concern_distance"]["mds"]
    assert [r["doc_id"] for r in out["doc_roster"] if not r["compared"]] == [f"{SCIENCE}_{i}.pdf" for i in (0, 1)]
    assert _recorded(out["distance_parameters_used"]) == (11, 4, [SCIENCE])
    for test in ("permanova_all_tech", "permanova_ai_vs_non_ai", "permdisp_multi_tech", "regimes"):
        assert out["concern_distance"][test] == removed["concern_distance"][test], test

    views = document_distance_views(
        **{k: out[k] for k in ("doc_roster", "concern_emd_matrix", "benefit_emd_matrix", "concern_distance", "benefit_distance")}
    )
    assert SCIENCE not in {r["technology"] for r in views["distance_tech_table"]}
    assert any(t["name"].startswith(SCIENCE) for t in views["concern_mds_spec"]["data"])
    assert "4-domain PERMANOVA" in views["concern_mds_spec"]["layout"]["title"]["text"]


def test_a_misspelt_exclusion_is_an_error(corpus):
    with pytest.raises(ValueError, match="matches no report: Science & research"):
        compute_shared_structure(**corpus, **LABELS, comparison_excluded_technologies="Science & research")


def test_the_mean_coverage_test_is_reported_beside_the_median(corpus):
    out = compute_shared_structure(**corpus, **LABELS, n_permutations=60)
    perm = out["concern_shared"]["permutation"]
    mean = perm["mean_coverage"]
    counts = out["concern_shared"]["present_tech_counts"]
    assert mean["observed"] == pytest.approx(np.mean(counts) / 5)
    assert perm["observed_median_coverage"] == pytest.approx(np.median(counts) / 5)
    assert 0.0 <= mean["pvalue"] <= 1.0 and mean["null_p05"] <= mean["null_mean"] <= mean["null_p95"]


def test_the_three_groups_on_the_roster_hold_47_28_and_19_reports():
    sources = yaml.safe_load((ROOT / "_data/corpus/sources.yml").read_text())
    excluded = yaml.safe_load((ROOT / "_data/05_shared/parameters.yml").read_text())[0][
        "comparison_excluded_technologies"
    ]
    params = yaml.safe_load((ROOT / "_data/07_fingerprint/parameters.yml").read_text())[0]
    labels = [s["seed_technology"] for s in sources]
    compared = [t for t, ok in zip(labels, compared_mask(labels, [excluded])) if ok]
    assert len(compared) == 71 and len(set(compared)) == 10
    groups = comparison_groups(compared, ai_label=params["ai_label"], data_label=params["data_label"])
    assert {name: sum(t in g_ for t in compared) for name, g_ in groups.items()} == {
        "all_other": 47,
        "excluding_data": 28,
        "data_only": 19,
    }
    assert not any({"AI", SCIENCE} & set(g_) for g_ in groups.values())


def test_each_comparison_uses_its_own_reports(corpus):
    out = compute_ai_fingerprint(
        **corpus, **LABELS, **LENSES, data_label=DATA, comparison_excluded_technologies=SCIENCE
    )
    by_name = out["concern_comparisons"]
    assert {k: (v["n_ai_reports"], v["n_non_ai_reports"]) for k, v in by_name.items()} == {
        "all_other": (4, 7),
        "excluding_data": (4, 4),
        "data_only": (4, 3),
    }
    assert out["concern_fingerprint"] == by_name["all_other"]
    data_only = by_name["data_only"]["cluster_gaps_pp"]
    assert data_only["technology_weighted"] == pytest.approx(data_only["pooled"])
    others = by_name["all_other"]["cluster_gaps_pp"]
    assert others["technology_weighted"] != pytest.approx(others["pooled"])


def test_an_absent_data_label_is_an_error_not_an_empty_comparison():
    with pytest.raises(ValueError, match="No reports to compare"):
        comparison_groups(["AI", "Nuclear"], ai_label="AI", data_label="Data")


def test_data_only_counts_technology_weighted_and_pooled_once():
    both = ["technology_weighted", "pooled", "document_weighted"]
    assert distinct_baselines("all_other", both) == both
    assert distinct_baselines("data_only", both) == ["technology_weighted", "document_weighted"]


def _row(comparison, run, gap):
    return {
        "outcome": "fingerprint", "kind": "concern", "lens_run": run, "sigma2_rule": "constrained",
        "baseline": "pooled", "threshold": None, "comparison": comparison,
        "estimates": {"lens_names": ["L0"], "lens_gaps_pp": [gap]},
    }


def test_a_finding_is_read_in_its_own_comparison():
    arms = {g.PRIMARY: g.index_arms([_row(c, r, gap) for c, gap in (("all_other", 2.0), ("data_only", -9.0)) for r in (0, 1)])}
    finding = {
        "id": "f", "outcome": "fingerprint", "kind": "concern", "measure": "lens_gap", "item": "L0",
        "holds_if": {"op": "gt", "value": 0.0}, "primary_value": 2.0,
    }
    matches = {g.PRIMARY: {"lenses": {"concern": {1: {"L0": {"match": "L0"}}}}}}
    choice = {"lens_run": 0, "sigma2_rule": "constrained", "baseline": "pooled", "threshold": 0.5}
    labels = {"concern": [], "benefit": []}
    default = g.evaluate_finding(finding, arms, matches, labels, choice)
    assert (default["comparison"], default["primary"], default["holds"], default["reverses"]) == ("all_other", 2.0, 1, 0)
    data = g.evaluate_finding({**finding, "comparison": "data_only"}, arms, matches, labels, choice)
    assert (data["primary"], data["holds"], data["reverses"]) == (-9.0, 0, 1)
    with pytest.raises(ValueError, match="comparison must be one of"):
        g.validate_finding({**finding, "comparison": "nuclear"})
    with pytest.raises(ValueError, match="only a fingerprint finding"):
        g.validate_finding({**finding, "outcome": "distance", "measure": "x", "comparison": "data_only"})
