"""Offline tests for the ``_compute`` candidates and ``analysis.lenses`` maths."""

from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd
import pytest
import yaml
from lynguine.access.io import LynguineSafeDumper

from _compute import (
    ai_fingerprint_views,
    check_embed_out_of_date,
    compute_ai_fingerprint,
    compute_document_emd,
    compute_shared_structure,
    compute_temporal_dynamics,
    document_distance_views,
    fetch_source,
    kmeans_by_kind,
    lens_grain_views,
    llm_extract_variant,
    llm_group_lenses,
    llm_label_clusters,
    ppca_lens_soft_weights,
    run_corpus_sensitivity,
    seed_corpus_metadata,
    segment_target,
    shared_structure_views,
    source_presence,
    temporal_dynamics_views,
)
from _compute._candidate import AdmissionError, Spec, candidate
from analysis.emd import (
    classical_mds,
    cosine_ground_cost,
    emd_distance_matrix,
    emd_pair,
    permanova,
    permdisp,
)
from analysis.lenses import (
    apply_repair,
    assign_to_nearest_lens,
    comembership_agreement,
    lens_basis,
    ppca_log_likelihood,
    select_sigma2,
    soft_weights,
    uncovered_clusters,
)
from analysis.shared_structure import cross_cutting_mask
from vongole.registry import check_spec_signature

CANDIDATES = [
    fetch_source,
    source_presence,
    seed_corpus_metadata,
    segment_target,
    llm_extract_variant,
    check_embed_out_of_date,
    kmeans_by_kind,
    llm_label_clusters,
    llm_group_lenses,
    ppca_lens_soft_weights,
    lens_grain_views,
    compute_shared_structure,
    shared_structure_views,
    compute_document_emd,
    document_distance_views,
    compute_ai_fingerprint,
    ai_fingerprint_views,
    compute_temporal_dynamics,
    temporal_dynamics_views,
    run_corpus_sensitivity,
]


def fake_complete(prompt, **kwargs):
    """Deterministic stand-in for an LLM that answers each prompt type."""
    if "Give a short label" in prompt:
        return json.dumps({"label": "fake label", "description": "fake description"})
    if "Assign each of the following clusters" in prompt:
        ids = [int(m) for m in re.findall(r"^(\d+):", prompt, re.M)]
        first = re.search(r"^- (.+?):", prompt, re.M).group(1)
        return json.dumps({"assignments": [{"cluster_id": i, "lenses": [first]} for i in ids]})
    n = int(re.search(r"Below are (\d+) clusters", prompt).group(1))
    names = re.findall(r"^- (.+)$", prompt, re.M)
    if not names:
        names = [f"Lens {j}" for j in range(3)]
    # Leave the last cluster out so coverage repair is exercised.
    lenses = [
        {"name": name, "description": "d", "cluster_ids": list(range(j, n - 1, len(names)))}
        for j, name in enumerate(names)
    ]
    return json.dumps({"framing_lenses": lenses})


@pytest.fixture
def corpus():
    rng = np.random.default_rng(0)
    centres = rng.normal(size=(6, 16))
    x = np.vstack([c + 0.05 * rng.normal(size=(20, 16)) for c in centres])
    kinds = ["concern"] * 60 + ["benefit"] * 60
    phrases = [f"phrase {i}" for i in range(120)]
    return x, phrases, kinds


@pytest.mark.parametrize("fn", CANDIDATES, ids=lambda f: f.__name__)
def test_candidate_spec_admits(fn):
    meta = fn.__candidate__
    meta["spec"].validate()
    check_spec_signature(meta["name"], meta["spec"], fn)
    assert meta["name"] == fn.__name__


def _assert_outputs_and_serialisable(fn, result):
    """Keys match Spec.outputs and every value serialises to JSON and LynguineSafeDumper YAML."""
    assert set(result) == set(fn.__candidate__["spec"].outputs)
    assert json.loads(json.dumps(result)) == result
    dumped = yaml.dump(result, Dumper=LynguineSafeDumper)
    assert yaml.safe_load(dumped) == result


def test_pipeline_offline(corpus):
    x, phrases, kinds = corpus
    km = kmeans_by_kind(list(x), phrases, kinds, n_clusters=6, seed=1, n_init=2, n_nearest=3)
    _assert_outputs_and_serialisable(kmeans_by_kind, km)
    assert isinstance(km["cluster_ids"], list) and len(km["cluster_ids"]) == 120
    # CIP-0009 vq_walk_figure: global_cluster_ids keeps concern and benefit cells disjoint.
    assert set(km["global_cluster_ids"][:60]) == set(range(6))
    assert set(km["global_cluster_ids"][60:]) == set(range(6, 12))
    c_cent = np.asarray(km["concern_centroids"])
    assert c_cent.shape == (6, 16)
    assert np.allclose(np.linalg.norm(c_cent, axis=1), 1.0)
    assert sum(km["concern_sizes"]) == 60
    assert all(len(e) == 3 for e in km["benefit_exemplars"])

    labels = llm_label_clusters(km["concern_exemplars"], km["benefit_exemplars"],
                                complete=fake_complete)
    _assert_outputs_and_serialisable(llm_label_clusters, labels)
    assert len(labels["concern_labels"]) == 6

    lenses = llm_group_lenses(
        labels["concern_labels"], labels["benefit_labels"],
        km["concern_centroids"], km["benefit_centroids"],
        n_lens_runs=3, concern_lenses="Alpha; Beta", benefit_lenses="",
        complete=fake_complete,
    )
    _assert_outputs_and_serialisable(llm_group_lenses, lenses)
    assert list(lenses["concern_lens_headline"]) == ["Alpha", "Beta"]
    assert len(lenses["benefit_lens_runs"]) == 3
    for mapping in lenses["concern_lens_runs"] + [lenses["concern_lens_headline"]]:
        assert uncovered_clusters(mapping, 6) == []
    assert lenses["lens_stability"]["concern"]["mean_jaccard"] == pytest.approx(1.0)

    weights = ppca_lens_soft_weights(
        km["concern_centroids"], km["benefit_centroids"],
        lenses["concern_lens_runs"], lenses["benefit_lens_runs"],
        lenses["concern_lens_headline"], lenses["benefit_lens_headline"],
        sigma2_log_min=-3, sigma2_log_max=0, sigma2_steps=5,
    )
    _assert_outputs_and_serialisable(ppca_lens_soft_weights, weights)
    w = np.asarray(weights["concern_soft_weights"])
    assert isinstance(weights["concern_soft_weights"], list)
    assert w.shape == (6, 2)
    assert np.allclose(w.sum(axis=1), 1.0)
    assert set(weights["sigma2_selected"]["concern"]) == {"constrained", "harder", "softer", "hard"}
    assert len(weights["soft_weight_arms"]["benefit"]) == 4 * 4

    # lens_grain_views works both before and after ppca_lens_soft_weights.
    pre_views = lens_grain_views(
        labels["concern_labels"],
        labels["benefit_labels"],
        km["concern_sizes"],
        km["benefit_sizes"],
        lenses["concern_lens_headline"],
        lenses["benefit_lens_headline"],
        lenses["lens_stability"],
    )
    _assert_outputs_and_serialisable(lens_grain_views, pre_views)
    assert len(pre_views["concern_lens_table"]) == 2
    assert pre_views["concern_sigma2_table"] == []
    assert pre_views["concern_sigma2_spec"] == {}

    post_views = lens_grain_views(
        labels["concern_labels"],
        labels["benefit_labels"],
        km["concern_sizes"],
        km["benefit_sizes"],
        lenses["concern_lens_headline"],
        lenses["benefit_lens_headline"],
        lenses["lens_stability"],
        weights["sigma2_curve"],
        weights["sigma2_selected"],
        weights["concern_soft_weights"],
        weights["benefit_soft_weights"],
    )
    _assert_outputs_and_serialisable(lens_grain_views, post_views)
    assert len(post_views["concern_sigma2_table"]) == 4
    assert "data" in post_views["concern_sigma2_spec"]
    assert all(row["soft_top"] for row in post_views["concern_lens_table"])


@pytest.mark.parametrize("missing", [None, "", float("nan"), np.nan, pd.NA])
def test_empty_store_str_inputs_fall_back(corpus, missing):
    """CIP-000B excludes str; candidates must tolerate None/''/NaN/pd.NA on str fields."""
    x, phrases, kinds = corpus
    km = kmeans_by_kind(list(x), phrases, kinds, n_clusters=4, seed=1, n_init=2, n_nearest=2)
    seen_models = []

    def spy_complete(prompt, *, model="gpt-4o-mini", **kwargs):
        seen_models.append(model)
        return fake_complete(prompt, model=model, **kwargs)

    labels = llm_label_clusters(
        km["concern_exemplars"], km["benefit_exemplars"],
        model=missing, complete=spy_complete,
    )
    assert all(m == "gpt-4o-mini" for m in seen_models)

    seen_models.clear()
    lenses = llm_group_lenses(
        labels["concern_labels"], labels["benefit_labels"],
        km["concern_centroids"], km["benefit_centroids"],
        n_lens_runs=2, concern_lenses=missing, benefit_lenses=missing,
        model=missing, complete=spy_complete,
    )
    assert all(m == "gpt-4o-mini" for m in seen_models)
    assert list(lenses["concern_lens_headline"]) == list(lenses["concern_lens_runs"][0])

    weights = ppca_lens_soft_weights(
        km["concern_centroids"], km["benefit_centroids"],
        lenses["concern_lens_runs"], lenses["benefit_lens_runs"],
        lenses["concern_lens_headline"], lenses["benefit_lens_headline"],
        sigma2_rules=missing, sigma2_log_min=-2, sigma2_log_max=0, sigma2_steps=3,
    )
    assert set(weights["sigma2_selected"]["concern"]) == {"constrained", "harder", "softer", "hard"}


def test_candidate_decorator_rejects_bound_and_shadows():
    """CIP-000A L0 gate: reject bound methods, admitted vongole names, and access names."""
    spec = Spec(inputs={"x": "int"}, outputs="int", effect="pure")

    class Box:
        def method(self, x: int) -> int:
            return x

    with pytest.raises(AdmissionError, match="bound methods"):
        candidate("fresh_bound_name", spec)(Box().method)

    with pytest.raises(AdmissionError, match="admitted vongole"):
        @candidate("word_count", spec)
        def _shadow_admitted(x: int) -> int:
            return x

    with pytest.raises(AdmissionError, match="lynguine access"):
        @candidate("today", spec)
        def _shadow_access(x: int) -> int:
            return x


def test_ppca_prefers_own_lens():
    rng = np.random.default_rng(1)
    a = rng.normal(size=(5, 8)) * 0.1
    b = a + 3.0
    ll_a = ppca_log_likelihood(a, lens_basis(a), 0.05)
    ll_b = ppca_log_likelihood(a, lens_basis(b), 0.05)
    assert np.all(ll_a > ll_b)
    w = soft_weights(np.vstack([a, b]), [lens_basis(a), lens_basis(b)], 0.05)
    assert np.all(w[:5, 0] > 0.99) and np.all(w[5:, 1] > 0.99)


def test_select_sigma2_rules():
    curve = [
        {"sigma2": 0.001, "mean_eff_support": 1.0, "mean_emd": 0.05},
        {"sigma2": 0.01, "mean_eff_support": 2.0, "mean_emd": 0.20},
        {"sigma2": 0.1, "mean_eff_support": 3.0, "mean_emd": 0.10},
        {"sigma2": 1.0, "mean_eff_support": 9.0, "mean_emd": 0.01},
    ]
    # n_lenses=10: band (2, 6) admits only effective support 3.0.
    assert select_sigma2(curve, "constrained", 10) == 0.1
    assert select_sigma2(curve, "harder", 10) == 0.01
    assert select_sigma2(curve, "softer", 10) == 1.0
    assert select_sigma2(curve, "hard", 10) == 0.001
    with pytest.raises(ValueError):
        select_sigma2(curve, "nope", 10)


def test_coverage_repair_and_fallback():
    mapping = {"A": {"description": "", "cluster_ids": [0]},
               "B": {"description": "", "cluster_ids": [1]}}
    repaired = apply_repair(mapping, json.dumps(
        {"assignments": [{"cluster_id": 2, "lenses": ["B", "Unknown"]}]}))
    assert repaired["B"]["cluster_ids"] == [1, 2]
    assert mapping["B"]["cluster_ids"] == [1]
    centroids = np.array([[1.0, 0.0], [0.0, 1.0], [0.1, 1.0], [1.0, 0.1]])
    filled = assign_to_nearest_lens(repaired, centroids)
    assert 3 in filled["A"]["cluster_ids"]
    assert uncovered_clusters(filled, 4) == []


def test_comembership_agreement_detects_difference():
    same = {"A": {"description": "", "cluster_ids": [0, 1]},
            "B": {"description": "", "cluster_ids": [2, 3]}}
    other = {"A": {"description": "", "cluster_ids": [0, 2]},
             "B": {"description": "", "cluster_ids": [1, 3]}}
    assert comembership_agreement([same, same], 4)["mean_jaccard"] == 1.0
    assert comembership_agreement([same, other], 4)["mean_jaccard"] == 0.0


def test_emd_pair_linear_programme():
    cost = np.array([[0.0, 1.0], [1.0, 0.0]])
    assert emd_pair([1, 0], [0, 1], cost) == pytest.approx(1.0)
    assert emd_pair([0.5, 0.5], [0.5, 0.5], cost) == pytest.approx(0.0)
    assert emd_pair([0.75, 0.25], [0.25, 0.75], cost) == pytest.approx(0.5)


def test_emd_pair_concentrated_weights_with_tiny_tail():
    """Concentrated PPCA weights at small sigma2 must not make HiGHS infeasible."""
    rng = np.random.default_rng(7)
    cost = rng.uniform(0.1, 1.0, size=(9, 10))
    a = np.array([1.1e-9, 1.3e-9, 8.8e-8, 3.1e-12, 1.5e-10,
                  0.999999893, 1.5e-8, 6.2e-10, 2.4e-10], dtype=float)
    b = np.array([8.5e-11, 7.6e-11, 6.0e-11, 3.2e-14, 3.0e-11,
                  7.8e-11, 7.7e-11, 3.2e-9, 0.999999996, 8.8e-18], dtype=float)
    val = emd_pair(a, b, cost)
    assert np.isfinite(val) and val >= 0.0


def test_emd_pair_prompt_b_k90_concentrated_soft_weights():
    """prompt_b_k90 04_grain hit HiGHS infeasibility on this 12×11 PPCA pair."""
    a = np.array([
        2.66500271e-10, 5.62108995e-13, 6.47480579e-08, 1.21206745e-07,
        7.90560137e-10, 9.48029630e-09, 2.22442894e-09, 9.99999778e-01,
        2.27026699e-08, 1.83561116e-17, 7.12493541e-11, 5.18381102e-11,
    ], dtype=float)
    b = np.array([
        7.44667475e-08, 1.46071556e-10, 7.60755522e-07, 2.65067380e-08,
        6.68522441e-08, 1.45012404e-06, 9.99983239e-01, 7.74759071e-09,
        6.66183974e-08, 6.85690734e-07, 1.36221463e-05,
    ], dtype=float)
    cost = np.full((12, 11), 0.3)
    cost[7, 6] = 0.17171334672358507
    val = emd_pair(a, b, cost)
    assert np.isfinite(val) and val >= 0.0
    assert val == pytest.approx(0.1717, abs=5e-4)


def test_assign_to_nearest_lens_ignores_empty_named_lens():
    """Empty named lenses must not produce NaN means that capture uncovered clusters."""
    mapping = {
        "Empty": {"description": "", "cluster_ids": []},
        "Near0": {"description": "", "cluster_ids": [0]},
        "Near1": {"description": "", "cluster_ids": [1]},
    }
    centroids = np.array([[1.0, 0.0], [0.0, 1.0], [0.05, 0.99]])
    filled = assign_to_nearest_lens(mapping, centroids)
    assert 2 in filled["Near1"]["cluster_ids"]
    assert filled["Empty"]["cluster_ids"] == []


@pytest.mark.parametrize("missing", [None, float("nan"), np.nan, pd.NA])
def test_missing_prerequisite_guards_raise_value_error(missing):
    with pytest.raises(ValueError, match="Fit k-means by kind"):
        llm_label_clusters(missing, [["p"]])
    with pytest.raises(ValueError, match="03_cluster"):
        llm_group_lenses(missing, [], [[1.0, 0.0]], [[1.0, 0.0]])
    with pytest.raises(ValueError, match="Group clusters into lenses"):
        ppca_lens_soft_weights([[1.0, 0.0]], [[1.0, 0.0]], missing, [], {}, {})
    with pytest.raises(ValueError, match="03_cluster"):
        compute_shared_structure(["d1"], ["AI"], ["concern"], missing, [], [])
    with pytest.raises(ValueError, match="03_cluster"):
        compute_document_emd(["d1"], ["AI"], [2024], ["concern"], missing, [], [])
    with pytest.raises(ValueError, match="04_grain"):
        compute_ai_fingerprint(
            ["d1"], ["AI"], ["concern"], [0], ["c0"], ["b0"],
            missing, ["L0"], [[1.0]], [[1.0]],
        )
    with pytest.raises(ValueError, match="03_cluster"):
        compute_temporal_dynamics(["d1"], ["AI"], [2024], ["concern"], missing, [], [])


def test_cross_cutting_mask_half_mean_and_any_presence():
    prom = {
        "AI": {0: 0.6, 1: 1.0, 2: 0.0},
        "Nuclear": {0: 0.5, 1: 0.0, 2: 0.0},
        "Quantum": {0: 0.5, 1: 0.0, 2: 0.0},
        "GM": {0: 0.4, 1: 0.0, 2: 0.0},
    }
    # Cluster 0 present in all 4 techs; cluster 1 only in AI; cluster 2 absent everywhere.
    assert cross_cutting_mask(prom, half_mean=True, tech_fraction=0.5) == {
        0: True,
        1: False,
        2: False,
    }
    # Under half_mean=False ("any presence"), cluster 2 (0.0 everywhere) must still be False.
    assert cross_cutting_mask(prom, half_mean=False, tech_fraction=0.5) == {
        0: True,
        1: False,
        2: False,
    }


def test_compute_shared_structure_and_views_round_trip_yaml():
    doc_ids = ["d_ai_1", "d_ai_1", "d_ai_2", "d_ai_2", "d_nuc_1", "d_nuc_1", "d_gm_1", "d_gm_1"]
    techs = ["AI", "AI", "AI", "AI", "Nuclear", "Nuclear", "GM", "GM"]
    kinds = ["concern", "benefit", "concern", "benefit", "concern", "benefit", "concern", "benefit"]
    # Cluster 0 appears across all 3 technologies; cluster 1 appears only in AI.
    cids = [0, 0, 1, 1, 0, 0, 0, 0]
    c_labels = [{"cluster_id": 0, "label": "Shared Governance"}, {"cluster_id": 1, "label": "AI Opacity"}]
    b_labels = [{"cluster_id": 0, "label": "Public Benefit"}, {"cluster_id": 1, "label": "AI Speed"}]

    res = compute_shared_structure(
        doc_ids,
        techs,
        kinds,
        cids,
        c_labels,
        b_labels,
        coverage_half_mean=True,
        crosscut_tech_fraction=0.5,
        n_permutations=50,
        seed=7,
    )
    assert res["concern_shared"]["cross_cutting"] == [True, False]
    assert res["benefit_shared"]["cross_cutting"] == [True, False]

    views = shared_structure_views(
        doc_ids=doc_ids,
        technologies=techs,
        concern_labels=c_labels,
        benefit_labels=b_labels,
        concern_sizes=[3, 1],
        benefit_sizes=[3, 1],
        concern_shared=res["concern_shared"],
        benefit_shared=res["benefit_shared"],
    )
    assert len(views["shared_headline_table"]) == 2
    assert len(views["tech_summary_table"]) == 3
    assert views["concern_cluster_table"][0]["label"] == "Shared Governance"
    assert views["concern_cluster_table"][0]["status"] == "Cross-cutting"
    assert "data" in views["shared_coverage_spec"]
    assert "data" in views["shared_permutation_spec"]

    dumped = yaml.dump({**res, **views}, Dumper=LynguineSafeDumper)
    reloaded = yaml.safe_load(dumped)
    assert reloaded["concern_shared"]["n_cross_cutting"] == 1


def test_run_corpus_sensitivity_reads_labels_from_series_columns():
    rng = np.random.default_rng(3)
    names = [f"AI_{i}" for i in range(4)] + [f"Nuc_{i}" for i in range(3)] + ["GM_0"]
    meta_techs = [n.split("_")[0] for n in names]
    meta_splits = ["AI" if n.startswith("AI") else "Other" for n in names]

    doc_ids, kinds, cids = [], [], []
    for d, name in enumerate(names):
        n_phr = 30 if d % 2 == 0 else 8
        for kind in ("concern", "benefit"):
            doc_ids += [f"{name}.pdf"] * n_phr
            kinds += [kind] * n_phr
            cids += list(rng.integers(0, 3, size=n_phr) + (0 if name.startswith("AI") else 1))
    centroids = rng.normal(size=(4, 5)).tolist()

    out = run_corpus_sensitivity(
        doc_ids,
        kinds,
        [int(c) for c in cids],
        centroids,
        centroids,
        meta_names=names,
        meta_technologies=meta_techs,
        meta_technologies_data_split=meta_splits,
        min_phrases_per_report="20",
        relative_prominence_fractions="0.25,0.75",
        min_reports_per_tech=2,
        n_permutations=19,
        seed=1,
    )
    _assert_outputs_and_serialisable(run_corpus_sensitivity, out)
    rows = {(r["check_id"], r["kind"]): r for r in out["corpus_sensitivity_table"]}
    assert set(c for c, _ in rows) == {
        "baseline",
        "min_phrases_20",
        "prominence_0.25",
        "prominence_0.75",
        "min_reports_per_tech_2",
        "metadata_split",
    }
    assert rows[("baseline", "concern")]["n_reports"] == 8
    assert rows[("baseline", "concern")]["n_technologies"] == 3
    assert rows[("min_phrases_20", "concern")]["n_reports"] == 4
    assert rows[("min_reports_per_tech_2", "concern")]["n_technologies"] == 2
    assert rows[("metadata_split", "concern")]["n_technologies"] == 2
    assert (
        rows[("prominence_0.25", "concern")]["n_cross_cutting"]
        >= rows[("prominence_0.75", "concern")]["n_cross_cutting"]
    )

    with pytest.raises(ValueError, match="absent from corpus metadata"):
        run_corpus_sensitivity(
            doc_ids,
            kinds,
            [int(c) for c in cids],
            centroids,
            centroids,
            meta_names=names[:-1],
            meta_technologies=meta_techs[:-1],
            meta_technologies_data_split=meta_splits[:-1],
            n_permutations=0,
        )


def test_stage_pages_keep_action_buttons_outside_collapsed_sections():
    """PopulateButton, ReloadButton, and SaveButton on 03..11 must not be collapsed inside Section."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    no_top_populate = {
        "00_fetch.md",
        "01_chunk.md",
        "02_extract.md",
        "02_embed.md",
        "09_prompt_sensitivity.md",
        "10_multiverse.md",
    }
    for page in sorted(root.glob("[01][0-9]_*.md")):
        text = page.read_text(encoding="utf-8")
        m = re.match(r"\A---\n(.*?)\n---", text, re.S)
        assert m is not None, f"{page.name} missing YAML frontmatter"
        front = yaml.safe_load(m.group(1))
        review = front.get("review") or []
        top_types = [entry.get("type") for entry in review if isinstance(entry, dict)]
        if page.name not in no_top_populate:
            assert "PopulateButton" in top_types, f"{page.name} missing top-level PopulateButton"
        for entry in review:
            if isinstance(entry, dict) and entry.get("type") == "Section":
                if not (entry.get("args") or {}).get("collapse", True):
                    continue
                nested_types = {
                    sub.get("type")
                    for sub in (entry.get("entries") or [])
                    if isinstance(sub, dict)
                }
                assert not (nested_types & {"PopulateButton", "ReloadButton", "SaveButton"}), (
                    f"{page.name} hides action buttons inside collapsed Section {entry.get('title')!r}"
                )


def test_emd_matrix_mds_permanova_and_permdisp():
    centroids = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    cost = cosine_ground_cost(centroids)
    dists = np.array(
        [
            [9.0, 1.0, 0.0],
            [8.0, 2.0, 0.0],
            [9.0, 0.5, 0.5],
            [8.5, 1.5, 0.0],
            [0.0, 1.0, 9.0],
            [0.5, 0.5, 9.0],
            [0.0, 2.0, 8.0],
            [0.0, 1.5, 8.5],
        ]
    )
    mat = emd_distance_matrix(dists, cost, max_workers=2)
    assert mat.shape == (8, 8)
    assert np.allclose(mat, mat.T)
    assert mat[0, 4] == pytest.approx(emd_pair(dists[0], dists[4], cost), abs=1e-9)

    mds = classical_mds(mat, n_components=2)
    assert len(mds["coords"]) == 8
    assert sum(mds["variance_explained"]) > 0.8

    groups = ["AI", "AI", "AI", "AI", "Nuclear", "Nuclear", "Nuclear", "Nuclear"]
    pm = permanova(mat, groups, n_permutations=499, seed=3)
    assert pm["r2"] > 0.7
    assert pm["pvalue"] < 0.06

    pd_res = permdisp(mat, groups, n_permutations=199, seed=4)
    assert pd_res["f_stat"] is not None
    assert 0.0 < pd_res["pvalue"] <= 1.0


def test_distance_fingerprint_and_temporal_candidates_round_trip_yaml():
    doc_ids = [
        "ai_2019", "ai_2019", "ai_2022", "ai_2022", "ai_2024", "ai_2024",
        "nuc_2020", "nuc_2020", "nuc_2021", "nuc_2021",
        "gm_2018", "gm_2018", "gm_2023", "gm_2023",
    ]
    techs = [
        "AI", "AI", "AI", "AI", "AI", "AI",
        "Nuclear", "Nuclear", "Nuclear", "Nuclear",
        "GM", "GM", "GM", "GM",
    ]
    years = [
        2019, 2019, 2022, 2022, 2024, 2024,
        2020, 2020, 2021, 2021,
        2018, 2018, 2023, 2023,
    ]
    kinds = ["concern", "benefit"] * 7
    cids = [0, 0, 0, 1, 1, 1, 2, 2, 2, 0, 2, 2, 1, 2]
    centroids = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    labels = [
        {"cluster_id": 0, "label": "Opacity"},
        {"cluster_id": 1, "label": "Safety"},
        {"cluster_id": 2, "label": "Cost"},
    ]
    soft_w = [[0.8, 0.2], [0.5, 0.5], [0.1, 0.9]]

    dist_out = compute_document_emd(
        doc_ids, techs, years, kinds, cids, centroids, centroids,
        ground_metric="cosine", permanova_permutations=99, run_permdisp=True, mds_components=2, seed=5,
    )
    _assert_outputs_and_serialisable(compute_document_emd, dist_out)
    dist_views = document_distance_views(
        doc_roster=dist_out["doc_roster"],
        concern_distance=dist_out["concern_distance"],
        benefit_distance=dist_out["benefit_distance"],
    )
    _assert_outputs_and_serialisable(document_distance_views, dist_views)
    assert len(dist_views["distance_permanova_table"]) >= 4
    assert "data" in dist_views["concern_mds_spec"]

    fp_out = compute_ai_fingerprint(
        doc_ids, techs, kinds, cids, labels, labels,
        ["Governance", "Economy"], ["Access", "Speed"],
        soft_w, soft_w,
    )
    _assert_outputs_and_serialisable(compute_ai_fingerprint, fp_out)
    fp_views = ai_fingerprint_views(
        concern_labels=labels,
        benefit_labels=labels,
        concern_sizes=[2, 2, 3],
        benefit_sizes=[2, 2, 3],
        concern_fingerprint=fp_out["concern_fingerprint"],
        benefit_fingerprint=fp_out["benefit_fingerprint"],
    )
    _assert_outputs_and_serialisable(ai_fingerprint_views, fp_views)
    assert len(fp_views["concern_lens_gap_table"]) == 2
    assert len(fp_views["concern_cluster_gap_table"]) == 3

    temp_out = compute_temporal_dynamics(
        doc_ids, techs, years, kinds, cids, centroids, centroids,
        windows="2017-2020,2021-2023,2024-2026",
        chatgpt_split="2017-2022,2023-2026",
        top_n_clusters=2,
        permanova_permutations=99,
        seed=9,
    )
    _assert_outputs_and_serialisable(compute_temporal_dynamics, temp_out)
    temp_views = temporal_dynamics_views(
        concern_labels=labels,
        benefit_labels=labels,
        concern_temporal=temp_out["concern_temporal"],
        benefit_temporal=temp_out["benefit_temporal"],
    )
    _assert_outputs_and_serialisable(temporal_dynamics_views, temp_views)
    assert len(temp_views["temporal_window_table"]) == 6
    assert "data" in temp_views["concern_temporal_spec"]


