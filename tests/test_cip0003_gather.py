"""CIP-0003 Stage 2: the gather over synthetic branches."""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pytest
import yaml

from _compute.gather import compute_multiverse_gather
from analysis import gather as g
from analysis.multiverse import enumerate_multiverse_configs

ROOT = Path(__file__).resolve().parent.parent

N_CLUSTERS = 6
DIM = 8
N_RUNS = 2
RULES = ["constrained", "harder"]
BASELINES = ["technology_weighted", "pooled"]
THRESHOLDS = [0.4, 0.5]
LENS = ["Alpha", "Beta", "Gamma"]
KINDS = ("concern", "benefit")


def _lens_mapping(names, perm):
    """Lens j holds primary clusters {2j, 2j+1}, renumbered through ``perm``."""
    return {
        n: {"description": "", "cluster_ids": [int(perm[2 * j]), int(perm[2 * j + 1])]}
        for j, n in enumerate(names)
    }


def _arms(prefix: str, lens_order, cluster_perm_inverse):
    """Arms rows for one branch, every gap positive for Alpha and negative otherwise."""
    rows = []

    def add(outcome, kind, estimates, **kw):
        rows.append(
            {
                "outcome": outcome,
                "kind": kind,
                "prompt": "A_current",
                "k": N_CLUSTERS,
                "lens_run": kw.get("lens_run"),
                "sigma2_rule": kw.get("sigma2_rule"),
                "baseline": kw.get("baseline"),
                "threshold": kw.get("threshold"),
                "comparison": kw.get("comparison"),
                "reference": kw.get("lens_run") == 0,
                "estimates": estimates,
            }
        )

    for kind in KINDS:
        # Primary cluster i sits at index cluster_perm_inverse[i] in this branch.
        cluster_gaps = [0.0] * N_CLUSTERS
        for i in range(N_CLUSTERS):
            cluster_gaps[cluster_perm_inverse[i]] = 3.0 if i == 0 else -1.0
        for run in range(0, N_RUNS + 1):
            names = ["Alpha", "Beta", "Gamma"] if run == 0 else [f"{prefix}{run}_{j}" for j in range(3)]
            # The primary run's own grouping (run 0) has Beta just above zero; the
            # free runs have it below, so a Beta finding reverses in all of them.
            gaps = [5.0, 1.0 if run == 0 else -1.0, -2.0]
            order = list(lens_order) if run else [0, 1, 2]
            est = {
                "lens_names": [names[j] for j in order],
                "lens_gaps_pp": [gaps[j] for j in order],
                "cluster_gaps_pp": cluster_gaps,
            }
            for rule in ("constrained",) if run == 0 else RULES:
                for baseline in BASELINES:
                    add(
                        "fingerprint", kind, est, lens_run=run, sigma2_rule=rule,
                        baseline=baseline, comparison="all_other",
                    )
        for thr in THRESHOLDS:
            add(
                "cross_cutting",
                kind,
                {"cross_cutting_fraction": 0.7, "coverage_pvalue": 0.5},
                threshold=thr,
            )
        add("distance", kind, {"permanova_ai_vs_non_ai": {"pvalue": 0.001}})
        add(
            "temporal",
            kind,
            {
                "window_entropy_kw": [0.92, 0.93, 0.94],
                "permanova_windows": {"pvalue": 0.2},
                "permanova_chatgpt_split": {"pvalue": 0.3},
            },
        )
    return rows


class Branch:
    def __init__(self, directory, centroids, perm, prefix, lens_order):
        self.directory = directory
        # perm[i] is the index in this branch of primary cluster i.
        self.perm = np.asarray(perm)
        inverse = np.empty_like(self.perm)
        inverse[self.perm] = np.arange(len(self.perm))
        self.centroids = {k: centroids[k][inverse] for k in KINDS}
        self.labels = {k: [{"label": f"{prefix}_c{inverse[i]}"} for i in range(N_CLUSTERS)] for k in KINDS}
        self.lens_headline = _lens_mapping(LENS, self.perm)
        self.runs = [_lens_mapping([f"{prefix}{r}_{j}" for j in range(3)], self.perm) for r in range(1, N_RUNS + 1)]
        self.arms = _arms(prefix, lens_order, self.perm)


@pytest.fixture()
def study():
    rng = np.random.default_rng(3)
    centroids = {k: rng.normal(size=(N_CLUSTERS, DIM)) for k in KINDS}
    ident = list(range(N_CLUSTERS))
    primary = Branch("_data/corpus", centroids, ident, "p", [0, 1, 2])
    # Same clusters, renumbered, with the lenses listed in another order.
    v1 = Branch("v1/_data/corpus", centroids, [3, 5, 1, 0, 4, 2], "v1", [2, 0, 1])
    v2 = Branch("_variants/v2/_data/corpus", centroids, [1, 0, 3, 2, 5, 4], "v2", [1, 2, 0])
    return centroids, [primary, v1, v2]


FINDINGS = [
    {
        "id": "alpha_positive",
        "group": "g",
        "statement": "Alpha is positive",
        "outcome": "fingerprint",
        "kind": "concern",
        "measure": "lens_gap",
        "item": "Alpha",
        "holds_if": {"op": "gt", "value": 0.0},
        "primary_value": 5.0,
    },
    {
        "id": "beta_positive",
        "outcome": "fingerprint",
        "kind": "concern",
        "measure": "lens_gap",
        "item": "Beta",
        "holds_if": {"op": "gt", "value": 0.0},
        "primary_value": 1.0,
    },
    {
        "id": "cluster_zero",
        "outcome": "fingerprint",
        "kind": "benefit",
        "measure": "cluster_gap",
        "item": "p_c0",
        "holds_if": {"op": "gt", "value": 0.0},
        "primary_value": 3.0,
    },
    {
        "id": "cross_cutting_majority",
        "outcome": "cross_cutting",
        "kind": "concern",
        "measure": "cross_cutting_fraction",
        "holds_if": {"op": "gt", "value": 0.5},
        "primary_value": 0.7,
    },
    {
        "id": "distance",
        "outcome": "distance",
        "kind": "concern",
        "measure": "permanova_ai_vs_non_ai.pvalue",
        "holds_if": {"op": "lt", "value": 0.05},
        "primary_value": 0.001,
    },
    {
        "id": "entropy",
        "outcome": "temporal",
        "kind": "concern",
        "measure": "window_entropy_kw",
        "reduce": "min",
        "holds_if": {"op": "ge", "value": 0.9},
        "primary_value": 0.92,
    },
]

GRID = dict(
    n_lens_runs=N_RUNS,
    sigma2_rules=",".join(RULES),
    baselines=",".join(BASELINES),
    thresholds=",".join(str(t) for t in THRESHOLDS),
    comparisons="all_other",
)


def _as_parquet(values):
    """A cell as `parquet_directory` returns it: numpy arrays, nested ones too."""
    out = np.empty(len(values), dtype=object)
    for i, v in enumerate(values):
        out[i] = v if isinstance(v, dict) else np.asarray(v)
    return out


def _call(branches, statuses=None, findings=None, **overrides):
    branches = list(branches)
    if statuses is None:
        statuses = [{"name": n, "declared": True, "status": "current"} for n in ("v1", "v2")]
    kwargs = dict(
        arms_source=[b.directory for b in branches],
        # multiverse_arms.yml holds a list of one record, with the rows inside it.
        arms=[[{"Name": "corpus", "multiverse_arms": b.arms}] for b in branches],
        lenses_source=[b.directory for b in branches],
        # lenses.yml holds a list of one record (04_grain's singleton row).
        lens_rows=[
            [
                {
                    "Name": "corpus",
                    "concern_lens_headline": b.lens_headline,
                    "benefit_lens_headline": b.lens_headline,
                    "concern_lens_runs": b.runs,
                    "benefit_lens_runs": b.runs,
                }
            ]
            for b in branches
        ],
        codebook_source=[b.directory for b in branches],
        concern_centroids=[_as_parquet(b.centroids["concern"]) for b in branches],
        benefit_centroids=[_as_parquet(b.centroids["benefit"]) for b in branches],
        concern_labels=[_as_parquet(b.labels["concern"]) for b in branches],
        benefit_labels=[_as_parquet(b.labels["benefit"]) for b in branches],
        variant_status=statuses,
        headline_findings=FINDINGS if findings is None else findings,
        match_min_cosine=0.8,
        **GRID,
    )
    kwargs.update(overrides)
    return compute_multiverse_gather(**kwargs)


def _finding(out, fid):
    return next(f for f in out["multiverse_findings"] if f["id"] == fid)


def test_branch_names_come_from_source_directory():
    assert g.branch_name("_data/corpus") == g.PRIMARY
    assert g.branch_name(".") == g.PRIMARY
    assert g.branch_name("") == g.PRIMARY
    assert g.branch_name("k60/_data/corpus") == "k60"
    assert g.branch_name("_variants/k60/_data/corpus") == "k60"


def test_matching_a_branch_to_itself_pairs_every_item_with_itself(study):
    centroids, branches = study
    primary = branches[0]
    data = {
        "centroids": {k: primary.centroids[k] for k in KINDS},
        "lenses": {k: {0: primary.lens_headline, **{i + 1: r for i, r in enumerate(primary.runs)}} for k in KINDS},
    }
    result = g.match_branch(data, data, min_cosine=0.8, n_lens_runs=N_RUNS)
    for kind in KINDS:
        assert [r["match"] for r in result["clusters"][kind]] == list(range(N_CLUSTERS))
        assert all(r["similarity"] == pytest.approx(1.0) for r in result["clusters"][kind])
        for rec in result["lenses"][kind][0].values():
            assert rec["similarity"] == pytest.approx(1.0)


def test_complete_gather_counts_and_verdicts(study):
    _, branches = study
    out = _call(branches)
    assert out["multiverse_complete"], out["multiverse_problems"]
    n = len(branches)
    assert out["n_fingerprint_results"] == 2 * n * N_RUNS * len(RULES) * len(BASELINES)
    assert out["n_cross_cutting_results"] == 2 * n * len(THRESHOLDS)
    assert out["n_distance_results"] == 2 * n
    assert out["n_temporal_results"] == 2 * n
    assert out["multiverse_summary"].startswith("alpha_positive")
    # Alpha is positive however the clusters are renumbered and the lenses ordered.
    alpha = _finding(out, "alpha_positive")
    assert alpha["holds"] == alpha["n_configurations"] == n * N_RUNS * len(RULES) * len(BASELINES)
    assert alpha["primary"] == 5.0
    # Beta is negative everywhere: it reverses, and is not "not found".
    beta = _finding(out, "beta_positive")
    assert beta["reverses"] == beta["n_configurations"] and beta["holds"] == 0
    # Cluster gaps have one result per branch and baseline.
    cluster = _finding(out, "cluster_zero")
    assert cluster["n_configurations"] == n * len(BASELINES) and cluster["holds"] == cluster["n_configurations"]
    assert _finding(out, "cross_cutting_majority")["n_configurations"] == n * len(THRESHOLDS)
    assert _finding(out, "distance")["n_configurations"] == n
    assert _finding(out, "entropy")["holds"] == n


def test_a_missing_branch_gives_incomplete_and_no_verdict(study):
    _, branches = study
    statuses = [{"name": "v1", "declared": True, "status": "current"},
                {"name": "v2", "declared": True, "status": "current"}]
    out = _call(branches[:2], statuses=statuses)
    assert not out["multiverse_complete"]
    assert out["multiverse_findings"] == []
    assert out["multiverse_summary"].startswith("Incomplete")
    assert "%" not in out["multiverse_summary"]
    assert any("v2" in p for p in out["multiverse_problems"])


def test_a_stale_branch_gives_incomplete_and_no_percentages(study):
    _, branches = study
    statuses = [{"name": "v1", "declared": True, "status": "out_of_date"},
                {"name": "v2", "declared": True, "status": "current"}]
    out = _call(branches, statuses=statuses)
    assert not out["multiverse_complete"]
    assert out["multiverse_summary"].startswith("Incomplete")
    assert any("v1" in p and "out_of_date" in p for p in out["multiverse_problems"])
    assert out["multiverse_findings"] == []


@pytest.mark.parametrize("statuses", [None, []])
def test_no_variant_status_is_incomplete_not_a_multiverse_of_one(study, statuses):
    _, branches = study
    out = _call(branches[:1], variant_status=statuses)
    assert not out["multiverse_complete"]
    assert any("no variant status" in p for p in out["multiverse_problems"])
    assert out["multiverse_summary"].startswith("Incomplete")


def test_no_headline_findings_is_incomplete(study):
    _, branches = study
    out = _call(branches, headline_findings=None)
    assert not out["multiverse_complete"]
    assert "no headline findings" in out["multiverse_problems"]


def test_a_branch_whose_arms_file_has_no_rows_is_missing_its_arms(study):
    _, branches = study
    broken = copy.deepcopy(branches)
    broken[2].arms = []
    out = _call(broken)
    assert "v2: missing arms" in out["multiverse_problems"]


def test_wrong_result_counts_make_the_gather_incomplete(study):
    _, branches = study
    broken = copy.deepcopy(branches)
    broken[1].arms = [r for r in broken[1].arms if not (r["outcome"] == "cross_cutting" and r["threshold"] == 0.4)]
    out = _call(broken)
    assert not out["multiverse_complete"]
    assert any("cross_cutting" in p for p in out["multiverse_problems"])


def test_an_unmatched_item_is_not_found_and_never_holds(study):
    centroids, branches = study
    broken = copy.deepcopy(branches)
    # Replace v1's centroids by vectors orthogonal to the primary's, so nothing matches.
    rng = np.random.default_rng(11)
    other = {k: rng.normal(size=(N_CLUSTERS, DIM)) for k in KINDS}
    for k in KINDS:
        broken[1].centroids[k] = other[k]
    out = _call(broken, match_min_cosine=0.99)
    assert out["multiverse_complete"]
    alpha = _finding(out, "alpha_positive")
    per_branch = N_RUNS * len(RULES) * len(BASELINES)
    assert alpha["not_found"] == per_branch
    assert alpha["holds"] == 2 * per_branch
    assert alpha["reverses"] == 0


def _with_finding(**changes):
    return [dict(f, **changes) if f["id"] == changes.get("id", "cluster_zero") else f for f in FINDINGS]


def _assert_withheld(out, problem):
    assert not out["multiverse_complete"]
    assert any(problem in p for p in out["multiverse_problems"]), out["multiverse_problems"]
    assert out["multiverse_findings"] == [] and out["multiverse_matches"] == {}


def test_a_renamed_cluster_withholds_the_verdict_and_is_named(study):
    _, branches = study
    out = _call(branches, findings=_with_finding(item="no such cluster"))
    _assert_withheld(out, "finding cluster_zero: 'no such cluster' is not in the primary run")
    # The page still says what the clusters are called now.
    names = [c["cluster"] for c in out["multiverse_primary"]["largest_cluster_gaps"]["benefit"]]
    assert names[0] == "p_c0"


def test_evaluating_an_unknown_cluster_is_an_error(study):
    centroids, branches = study
    arms = {g.PRIMARY: g.index_arms(branches[0].arms)}
    with pytest.raises(ValueError, match="not a primary benefit cluster label"):
        g.evaluate_finding(
            dict(FINDINGS[2], item="no such cluster"), arms, {}, {k: ["p_c0"] for k in KINDS},
            {"lens_run": 0, "sigma2_rule": "constrained", "baseline": "pooled", "threshold": 0.5},
        )


def test_a_cluster_name_used_twice_withholds_the_verdict(study):
    _, branches = study
    twice = copy.deepcopy(branches)
    twice[0].labels["benefit"][4] = {"label": "p_c0"}
    _assert_withheld(_call(twice), "'p_c0' names more than one cluster")


def test_a_finding_with_an_old_primary_value_withholds_the_verdict(study):
    _, branches = study
    out = _call(branches, findings=_with_finding(primary_value=3.02))
    _assert_withheld(out, "the primary run now gives 3, recorded 3.02")
    assert _call(branches, findings=_with_finding(primary_value=3.004))["multiverse_complete"]


def test_a_finding_that_fails_in_the_primary_run_withholds_the_verdict(study):
    _, branches = study
    out = _call(branches, findings=_with_finding(holds_if={"op": "lt", "value": 0.0}))
    _assert_withheld(out, "finding cluster_zero: does not hold in the primary run")


@pytest.mark.parametrize("cut_off", [None, float("nan"), 0.0, 1.5])
def test_no_usable_cut_off_withholds_the_verdict(study, cut_off):
    _, branches = study
    _assert_withheld(_call(branches, match_min_cosine=cut_off), "match_min_cosine is")


def test_the_primary_run_alone_gives_what_restating_needs(study):
    _, branches = study
    out = _call(branches[:1], statuses=[], match_min_cosine=None)
    primary = out["multiverse_primary"]
    assert {f["id"]: f["value"] for f in primary["findings"]} == {f["id"]: f["primary_value"] for f in FINDINGS}
    assert not any(f["problem"] for f in primary["findings"])
    assert primary["lens_gaps"]["concern"] == [
        {"lens": "Alpha", "gap": 5.0}, {"lens": "Beta", "gap": 1.0}, {"lens": "Gamma", "gap": -2.0},
    ]
    # The free runs hold the same clusters as run 0, so matched pairs are identical.
    for kind in KINDS:
        matching = primary["matching"][kind]
        assert matching["matched"]["n"] == N_RUNS * len(LENS)
        assert matching["others"]["n"] == N_RUNS * len(LENS) * (len(LENS) - 1)
        assert matching["matched"]["min"] == pytest.approx(1.0)
        assert matching["others"]["max"] < 0.99


def test_no_item_is_matched_twice():
    # Both references are nearest to the first vector; only the closer one keeps it.
    reference = np.array([[1.0, 0.1], [1.0, 0.3]])
    other = np.array([[1.0, 0.0], [-1.0, 0.0]])
    first, second = g.match_vectors(reference, other, min_cosine=0.5)
    assert first["match"] == 0 and not first["contested"]
    assert second["match"] is None and second["contested"]
    assert second["similarity"] == pytest.approx(1.0 / np.hypot(1.0, 0.3))


def test_a_pair_below_the_cut_off_does_not_displace_one_above_it():
    reference = np.array([[1.0, 0.0], [0.9, np.sqrt(1 - 0.81)]])
    other = np.array([[1.0, 0.0]])
    assert [m["match"] for m in g.match_vectors(reference, other, 0.95)] == [0, None]
    low = g.match_vectors(np.array([[0.0, 1.0]]), other, 0.5)[0]
    assert low["match"] is None and not low["contested"]


def test_a_shift_shared_by_every_centroid_changes_no_match(study):
    _, branches = study
    data = [
        {"centroids": b.centroids, "lenses": {k: {0: b.lens_headline, 1: b.runs[0]} for k in KINDS}}
        for b in branches[:2]
    ]
    shifted = {**data[1], "centroids": {k: v + 50.0 for k, v in data[1]["centroids"].items()}}
    plain = g.match_branch(*data, min_cosine=0.8, n_lens_runs=1)
    moved = g.match_branch(data[0], shifted, min_cosine=0.8, n_lens_runs=1)
    for kind in KINDS:
        assert [r["match"] for r in plain["clusters"][kind]] == [3, 5, 1, 0, 4, 2]
        assert [r["match"] for r in moved["clusters"][kind]] == [3, 5, 1, 0, 4, 2]
        assert {n: r["match"] for n, r in moved["lenses"][kind][1].items()} == {
            n: r["match"] for n, r in plain["lenses"][kind][1].items()
        }

def test_the_axis_that_moves_a_finding_most_is_reported(study):
    _, branches = study
    broken = copy.deepcopy(branches)
    # Alpha falls below zero in the pooled baseline, in every branch.
    for b in broken:
        for r in b.arms:
            if r["outcome"] == "fingerprint" and r["kind"] == "concern" and r["baseline"] == "pooled" and r["lens_run"]:
                n = len(r["estimates"]["lens_gaps_pp"])
                alpha_at = r["estimates"]["lens_gaps_pp"].index(5.0)
                gaps = [-1.0] * n
                gaps[alpha_at] = -4.0
                r["estimates"] = dict(r["estimates"], lens_gaps_pp=gaps)
    out = _call(broken)
    alpha = _finding(out, "alpha_positive")
    assert alpha["reverses"] > 0
    assert g.moves_most(alpha["axis_spreads"]) == "baseline"


def test_the_grid_reproduces_the_600_configurations():
    reps = [{"name": f"r{i}", "k": 75, "prompt": "A_current"} for i in range(5)]
    configs = enumerate_multiverse_configs(reps)
    expected = g.expected_counts(
        5,
        {
            "n_lens_runs": 5,
            "sigma2_rules": ["constrained", "harder", "softer", "hard"],
            "baselines": ["technology_weighted", "pooled"],
            "thresholds": [0.4, 0.5, 0.6],
            "comparisons": ["all_other"],
        },
    )
    assert len(configs) == 600
    assert expected["fingerprint"]["concern"] == 200
    assert expected["cross_cutting"]["concern"] == 15
    assert expected["distance"]["concern"] == expected["temporal"]["concern"] == 5
    # 600 = 5 branches x (40 fingerprint arms x 3 thresholds).
    assert 5 * (200 // 5) * (15 // 5) == len(configs)


def test_shipped_findings_name_one_lens_or_cluster_each():
    doc = yaml.safe_load((ROOT / "_data/10_multiverse/findings.yml").read_text())
    findings = doc[0]["headline_findings"]
    named = [f for f in findings if f["measure"] in g.ITEM_MEASURES]
    assert len(findings) == 25 and len(named) == 15
    assert all(isinstance(f["item"], str) and "items" not in f for f in named)


def test_shipped_findings_are_valid():
    doc = yaml.safe_load((ROOT / "_data/10_multiverse/findings.yml").read_text())
    findings = doc[0]["headline_findings"]
    assert len(findings) == len({f["id"] for f in findings})
    for f in findings:
        g.validate_finding(f)
