"""CIP-0003 Stage 1: the 10_arms candidate (cheap arms inside one branch)."""

from __future__ import annotations

import numpy as np
import pytest

from _compute.arms import compute_multiverse_arms, cross_cutting_at_threshold
from _compute.fingerprint import compute_ai_fingerprint
from _compute.lenses import ppca_lens_soft_weights
from analysis.shared_structure import shared_structure_for_kind

N_K = 6


def _lens_runs(prefix: str) -> list[dict]:
    runs = []
    for r in range(1, 6):
        names = [f"{prefix}_r{r}_L{j}" for j in range(3)]
        runs.append(
            {
                n: {"description": n, "cluster_ids": [c for c in range(N_K) if (c + r) % 3 == j]}
                for j, n in enumerate(names)
            }
        )
    return runs


def _headline(prefix: str) -> dict:
    return {
        f"{prefix}_canon_{j}": {"description": "", "cluster_ids": [c for c in range(N_K) if c % 3 == j]}
        for j in range(3)
    }


@pytest.fixture(scope="module")
def branch() -> dict:
    rng = np.random.default_rng(7)
    c_head, b_head = _headline("c"), _headline("b")
    c_runs, b_runs = _lens_runs("C"), _lens_runs("B")
    ppca = ppca_lens_soft_weights(
        concern_centroids=rng.normal(size=(N_K, 4)).tolist(),
        benefit_centroids=rng.normal(size=(N_K, 4)).tolist(),
        concern_lens_runs=c_runs,
        benefit_lens_runs=b_runs,
        concern_lens_headline=c_head,
        benefit_lens_headline=b_head,
        sigma2_rules="constrained,harder,softer,hard",
    )
    doc_ids = ["d_ai_1", "d_ai_1", "d_ai_2", "d_ai_2", "d_bio_1", "d_bio_1", "d_nano_1", "d_nano_1"]
    techs = ["AI", "AI", "AI", "AI", "Biotechnology", "Biotechnology", "Nanotechnology", "Nanotechnology"]
    kinds = ["concern", "benefit"] * 4
    cids = [0, 1, 2, 3, 4, 5, 1, 2]
    common = dict(doc_ids=doc_ids, technologies=techs, kinds=kinds, cluster_ids=cids)
    shared = {
        kind: shared_structure_for_kind(**common, kind=kind, n_clusters=N_K, n_permutations=50, seed=0)
        for kind in ("concern", "benefit")
    }
    permanova = {"n": 3, "n_groups": 2, "r2": 0.4, "pseudo_f": 1.3, "pvalue": 0.02, "extra": "dropped"}
    distance = {
        kind: {"n_active_reports": 4, "permanova_ai_vs_non_ai": permanova, "permanova_all_tech": permanova}
        for kind in ("concern", "benefit")
    }
    temporal = {
        kind: {
            "n_ai_reports": 2,
            "window_summaries": [
                {"window": "2016-2019", "normalised_entropy_kw": 0.95, "normalised_entropy_fixed_k": 0.93},
                {"window": "2020-2024", "normalised_entropy_kw": 0.97, "normalised_entropy_fixed_k": 0.96},
            ],
            "permanova_windows": permanova,
            "permanova_chatgpt_split": permanova,
        }
        for kind in ("concern", "benefit")
    }
    return dict(
        **common,
        concern_labels=[{"label": f"CL{i}"} for i in range(N_K)],
        benefit_labels=[{"label": f"BL{i}"} for i in range(N_K)],
        soft_weight_arms=ppca["soft_weight_arms"],
        concern_lens_headline=c_head,
        benefit_lens_headline=b_head,
        concern_lens_runs=c_runs,
        benefit_lens_runs=b_runs,
        lens_arm_names=ppca["lens_arm_names"],
        concern_shared=shared["concern"],
        benefit_shared=shared["benefit"],
        concern_distance=distance["concern"],
        benefit_distance=distance["benefit"],
        concern_temporal=temporal["concern"],
        benefit_temporal=temporal["benefit"],
    )


@pytest.fixture(scope="module")
def arms(branch) -> dict:
    return compute_multiverse_arms(**branch, prompt_variant="B_neutral", n_lens_runs=5)


def test_row_counts_match_the_stage_checks(arms):
    rows = arms["multiverse_arms"]
    assert arms["n_fingerprint_arms"] == 80
    assert arms["n_reference_arms"] == 4
    assert arms["n_cross_cutting_arms"] == 6
    assert len(rows) == 94
    by_outcome = {}
    for r in rows:
        by_outcome[r["outcome"]] = by_outcome.get(r["outcome"], 0) + 1
    assert by_outcome == {"fingerprint": 84, "cross_cutting": 6, "distance": 2, "temporal": 2}
    assert {r["prompt"] for r in rows} == {"B_neutral"}
    assert {r["k"] for r in rows} == {N_K}
    free = {(r["kind"], r["lens_run"], r["sigma2_rule"], r["baseline"]) for r in rows if r["outcome"] == "fingerprint" and not r["reference"]}
    assert len(free) == 80
    assert {lr for _, lr, _, _ in free} == {1, 2, 3, 4, 5}


def test_reference_rows_equal_the_headline_fingerprint(branch, arms):
    fp = compute_ai_fingerprint(
        doc_ids=branch["doc_ids"],
        technologies=branch["technologies"],
        kinds=branch["kinds"],
        cluster_ids=branch["cluster_ids"],
        concern_labels=branch["concern_labels"],
        benefit_labels=branch["benefit_labels"],
        soft_weight_arms=branch["soft_weight_arms"],
        lens_arm_names=branch["lens_arm_names"],
        concern_lens_headline=branch["concern_lens_headline"],
        benefit_lens_headline=branch["benefit_lens_headline"],
        concern_lens_runs=branch["concern_lens_runs"],
        benefit_lens_runs=branch["benefit_lens_runs"],
        lens_run=0,
        sigma2_rule="constrained",
    )
    refs = {(r["kind"], r["baseline"]): r for r in arms["multiverse_arms"] if r["reference"]}
    assert set(refs) == {(k, b) for k in ("concern", "benefit") for b in ("technology_weighted", "pooled")}
    for kind in ("concern", "benefit"):
        ref = refs[(kind, "technology_weighted")]
        assert ref["lens_run"] == 0 and ref["sigma2_rule"] == "constrained"
        expected = fp[f"{kind}_fingerprint"]
        assert ref["estimates"]["lens_names"] == list(expected["lens_names"])
        assert ref["estimates"]["lens_gaps_pp"] == list(expected["lens_gaps_pp"]["technology_weighted"])
        assert ref["estimates"]["cluster_gaps_pp"] == list(expected["cluster_gaps_pp"]["technology_weighted"])


def test_free_runs_use_their_own_lens_names(arms):
    for r in arms["multiverse_arms"]:
        if r["outcome"] == "fingerprint" and not r["reference"] and r["kind"] == "concern":
            assert r["estimates"]["lens_names"] == [f"C_r{r['lens_run']}_L{j}" for j in range(3)]
            assert np.all(np.isfinite(r["estimates"]["lens_gaps_pp"]))


def test_threshold_half_reproduces_the_shared_stage(branch, arms):
    for kind in ("concern", "benefit"):
        shared = branch[f"{kind}_shared"]
        row = next(
            r for r in arms["multiverse_arms"]
            if r["outcome"] == "cross_cutting" and r["kind"] == kind and r["threshold"] == 0.5
        )
        assert row["estimates"]["n_cross_cutting"] == shared["n_cross_cutting"]
        assert row["estimates"]["cross_cutting_fraction"] == pytest.approx(shared["cross_cutting_fraction"])
        assert row["estimates"]["min_techs_required"] == shared["min_techs_required"]
        assert row["estimates"]["coverage_pvalue"] == shared["permutation"]["pvalue"]


def test_cross_cutting_count_falls_as_threshold_rises(branch):
    shared = branch["concern_shared"]
    counts = [cross_cutting_at_threshold(shared, t)["n_cross_cutting"] for t in (0.3, 0.5, 0.7, 1.0)]
    assert counts == sorted(counts, reverse=True)


def test_distance_and_temporal_summaries_are_copied(arms):
    dist = next(r for r in arms["multiverse_arms"] if r["outcome"] == "distance" and r["kind"] == "concern")
    assert dist["estimates"]["n_active_reports"] == 4
    assert dist["estimates"]["permanova_ai_vs_non_ai"] == {"n": 3, "n_groups": 2, "r2": 0.4, "pseudo_f": 1.3, "pvalue": 0.02}
    temp = next(r for r in arms["multiverse_arms"] if r["outcome"] == "temporal" and r["kind"] == "benefit")
    assert temp["estimates"]["window_labels"] == ["2016-2019", "2020-2024"]
    assert temp["estimates"]["window_entropy_kw"] == [0.95, 0.97]
    assert temp["estimates"]["permanova_chatgpt_split"]["pvalue"] == 0.02


@pytest.mark.parametrize("field", ["concern_shared", "benefit_distance", "concern_temporal"])
def test_missing_inherited_result_raises(branch, field):
    kwargs = dict(branch)
    kwargs[field] = None
    with pytest.raises(ValueError, match=field):
        compute_multiverse_arms(**kwargs)


def test_bad_threshold_raises(branch):
    with pytest.raises(ValueError, match="threshold"):
        compute_multiverse_arms(**branch, arm_crosscut_thresholds="0.5,1.5")


def test_three_comparisons_give_the_counts_the_stage_checks_expect(branch):
    """CIP-0005: 100 fingerprint results per kind, 220 rows, as 10_arms.md checks."""
    import re
    from pathlib import Path

    relabelled = {"Biotechnology": "Data and digital technologies"}
    techs = [relabelled.get(t, t) for t in branch["technologies"]]
    out = compute_multiverse_arms(
        **{**branch, "technologies": techs},
        n_lens_runs=5,
        data_label="Data and digital technologies",
    )
    rows = out["multiverse_arms"]
    page = (Path(__file__).resolve().parents[1] / "10_arms.md").read_text()
    for column, found in (
        ("n_fingerprint_arms", out["n_fingerprint_arms"]),
        ("n_cross_cutting_arms", out["n_cross_cutting_arms"]),
        ("multiverse_arms", len(rows)),
    ):
        assert int(re.search(rf"column: {column}\n    expect: (\d+)", page).group(1)) == found
    free = [r for r in rows if r["outcome"] == "fingerprint" and not r["reference"]]
    per_kind = {}
    for r in free:
        if r["kind"] == "concern":
            per_kind[r["comparison"]] = per_kind.get(r["comparison"], 0) + 1
    assert per_kind == {"all_other": 40, "excluding_data": 40, "data_only": 20}
    assert out["n_reference_arms"] == 10
    assert out["arms_parameters_used"]["n_reports"] == 4
    cc = next(r for r in rows if r["outcome"] == "cross_cutting")
    assert cc["estimates"]["coverage_mean_pvalue"] is not None
