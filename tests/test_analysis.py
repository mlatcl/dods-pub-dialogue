"""Unit tests for write-up estimators (no LLM / no PDFs)."""

from __future__ import annotations

import numpy as np

from analysis.tech_filter import filter_tech_phrases
from analysis.shared_structure import (
    relative_prominence,
    cross_cutting_mask,
)
from analysis.emd import cosine_ground_cost
from analysis.temporal import normalised_entropy, parse_windows
from analysis.multiverse import enumerate_multiverse_configs, multiverse_representations
from analysis.cluster import l2_normalise, nearest_phrase_indices
from analysis.fingerprint import gaps_pp, technology_weighted_baseline


def test_tech_filter_drops_ai_phrase():
    retained, dropped = filter_tech_phrases(
        ["unfair automated decisions", "AI misuse of personal data"]
    )
    assert "unfair automated decisions" in retained
    assert any("AI misuse" in p for p, _ in dropped)


def test_cross_cutting_six_of_eleven():
    # 11 techs, cluster present strongly in 6 → cross-cutting
    clusters = ["c0"]
    prom = {f"t{i}": {"c0": 0.2 if i < 6 else 0.0} for i in range(11)}
    # mean = (6*0.2)/11 ≈ 0.109; half mean ≈ 0.055; six techs at 0.2 pass
    mask = cross_cutting_mask(prom, tech_fraction=0.5)
    assert mask["c0"] is True


def test_cosine_ground_self_zero():
    rng = np.random.default_rng(0)
    x = l2_normalise(rng.normal(size=(5, 8)))
    c = cosine_ground_cost(x)
    assert np.allclose(np.diag(c), 0.0, atol=1e-6)
    assert np.all(c >= -1e-6)


def test_normalised_entropy_uniform():
    p = [0.25, 0.25, 0.25, 0.25]
    assert abs(normalised_entropy(p) - 1.0) < 1e-9


def test_parse_windows():
    w = parse_windows("2017-2020,2021-2023,2024-2026")
    assert len(w) == 3
    assert w[0] == (2017, 2020, "2017-2020")


def test_multiverse_count_600():
    import yaml
    from pathlib import Path

    data = Path(__file__).resolve().parents[1] / "_data"
    variants = yaml.safe_load((data / "10_multiverse" / "variants.yml").read_text())
    reps = multiverse_representations(variants, primary_k=75, primary_prompt="A_current")
    assert [(r["k"], r["prompt"]) for r in reps] == [
        (75, "A_current"),
        (60, "A_current"),
        (90, "A_current"),
        (75, "B_broader"),
        (75, "C_no_decon"),
    ]
    configs = enumerate_multiverse_configs(reps)
    assert len(configs) == 600


def test_fingerprint_gaps():
    clusters = ["a", "b"]
    ai = {"a": 0.5, "b": 0.5}
    base = {"a": 0.4, "b": 0.6}
    g = gaps_pp(ai, base, clusters)
    assert abs(g["a"] - 10.0) < 1e-9
    assert abs(g["b"] + 10.0) < 1e-9


def test_nearest_phrases():
    # Two centroids near first/last rows
    emb = np.array([[1.0, 0.0], [0.9, 0.1], [0.0, 1.0]], dtype=float)
    cents = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=float)
    idx = nearest_phrase_indices(emb, cents, n_nearest=2)
    assert idx.shape == (2, 2)
    assert idx[0, 0] == 0
