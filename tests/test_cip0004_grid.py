"""CIP-0004: prompt-by-k variants and reuse of existing B/C stores."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
import yaml

from analysis.gather import expected_counts
from analysis.multiverse import enumerate_multiverse_configs, multiverse_representations
from referia.assess.pipeline_run import open_stage_reviewer
from referia.assess.variants import (
    build_variant_folder,
    first_changed_stage,
    load_study_stages,
    load_variants,
    owned_stages,
    record_stage_inputs,
)
from scripts.reuse_prompt_grain import REUSE_PATHS, reuse_prompt_grain
from tests.test_cip0003_gather import _call, study  # study is a fixture
from tests.test_dataflow_architecture import ROOT, _stage_workspace

PHASE1 = {
    "k60": {"03_cluster": {"n_vq": 60}},
    "k90": {"03_cluster": {"n_vq": 90}},
    "prompt_b": {"02_extract": {"prompt_variant": "B_broader"}},
    "prompt_b_k60": {
        "02_extract": {"prompt_variant": "B_broader"},
        "03_cluster": {"n_vq": 60},
    },
    "prompt_b_k90": {
        "02_extract": {"prompt_variant": "B_broader"},
        "03_cluster": {"n_vq": 90},
    },
    "prompt_c": {"02_extract": {"prompt_variant": "C_no_decon"}},
    "prompt_c_k60": {
        "02_extract": {"prompt_variant": "C_no_decon"},
        "03_cluster": {"n_vq": 60},
    },
    "prompt_c_k90": {
        "02_extract": {"prompt_variant": "C_no_decon"},
        "03_cluster": {"n_vq": 90},
    },
}

K105 = {
    "k105": {"03_cluster": {"n_vq": 105}},
    "prompt_b_k105": {
        "02_extract": {"prompt_variant": "B_broader"},
        "03_cluster": {"n_vq": 105},
    },
    "prompt_c_k105": {
        "02_extract": {"prompt_variant": "C_no_decon"},
        "03_cluster": {"n_vq": 105},
    },
}

DECLARED = {**PHASE1, **K105}

GRID = {
    "n_lens_runs": 5,
    "sigma2_rules": ["constrained", "harder", "softer", "hard"],
    "baselines": ["technology_weighted", "pooled"],
    "thresholds": [0.4, 0.5, 0.6],
    "comparisons": ["all_other", "excluding_data", "data_only"],
}


def test_study_declares_the_phase1_prompt_by_k_grid():
    stages = load_study_stages(ROOT)
    variants = load_variants(ROOT)
    assert {v.name: v.set for v in variants} == DECLARED
    for v in variants:
        first = first_changed_stage(stages, v)
        owned = owned_stages(stages, v)
        assert owned[0] == first and owned[-1] == "10_arms"
        assert not {"09_prompt_sensitivity", "10_multiverse", "11_corpus_sensitivity"} & set(owned)
        if "02_extract" in v.set and "03_cluster" in v.set:
            assert first == "02_extract"
        elif "03_cluster" in v.set:
            assert first == "03_cluster"
        else:
            assert first == "02_extract"


def test_phase1_grid_gives_nine_representations_and_1080_configs():
    variants = [{"name": name, "set": spec} for name, spec in PHASE1.items()]
    reps = multiverse_representations(variants, primary_k=75, primary_prompt="A_current")
    names = {r["name"] for r in reps}
    assert names == {"primary", *PHASE1}
    assert len(reps) == 9
    configs = enumerate_multiverse_configs(reps)
    counts = expected_counts(9, GRID)
    assert len(configs) == 1080
    assert counts["fingerprint"]["concern"] == 900
    assert counts["cross_cutting"]["concern"] == 27
    assert counts["distance"]["concern"] == counts["temporal"]["concern"] == 9


def test_k105_grid_gives_twelve_representations_and_1440_configs():
    variants = yaml.safe_load((ROOT / "_data" / "10_multiverse" / "variants.yml").read_text())
    reps = multiverse_representations(variants, primary_k=75, primary_prompt="A_current")
    names = {r["name"] for r in reps}
    assert names == {"primary", *DECLARED}
    assert ("k105" in names) and ("prompt_b_k105" in names) and ("prompt_c_k105" in names)
    by_name = {r["name"]: r for r in reps}
    assert by_name["k105"]["k"] == 105 and by_name["k105"]["prompt"] == "A_current"
    assert by_name["prompt_b_k105"]["k"] == 105
    assert by_name["prompt_b_k105"]["prompt"] == "B_broader"
    assert by_name["prompt_c_k105"]["prompt"] == "C_no_decon"
    configs = enumerate_multiverse_configs(reps)
    counts = expected_counts(12, GRID)
    assert len(configs) == 1440
    assert counts["fingerprint"]["concern"] == 1200
    assert counts["cross_cutting"]["concern"] == 36
    assert counts["distance"]["concern"] == counts["temporal"]["concern"] == 12


@pytest.mark.parametrize(
    "n_branches,fingerprint,cross_cutting",
    [(5, 500, 15), (9, 900, 27), (12, 1200, 36), (15, 1500, 45)],
)
def test_expected_counts_scale_with_the_declared_grid(n_branches, fingerprint, cross_cutting):
    counts = expected_counts(n_branches, GRID)
    assert counts["fingerprint"]["concern"] == fingerprint
    assert counts["cross_cutting"]["concern"] == cross_cutting
    assert counts["distance"]["concern"] == n_branches
    assert counts["temporal"]["benefit"] == n_branches


def test_page_checks_match_declared_grid_expected_counts():
    page = (ROOT / "10_multiverse.md").read_text()
    counts = expected_counts(12, GRID)
    expects = {
        "n_branches": 12,
        "n_fingerprint_results": counts["fingerprint"]["concern"] * 2,
        "n_cross_cutting_results": counts["cross_cutting"]["concern"] * 2,
        "n_distance_results": counts["distance"]["concern"] * 2,
        "n_temporal_results": counts["temporal"]["concern"] * 2,
    }
    for column, expect in expects.items():
        match = re.search(rf"column: {column}\n    expect: (\d+)", page)
        assert match is not None, column
        assert int(match.group(1)) == expect, column


@pytest.mark.parametrize("status", ["not_run", "out_of_date"])
def test_a_missing_or_stale_new_branch_makes_the_gather_incomplete(study, status):
    _, branches = study
    statuses = [
        {"name": "v1", "declared": True, "status": "current"},
        {"name": "v2", "declared": True, "status": "current"},
        {"name": "prompt_b_k60", "declared": True, "status": status},
    ]
    out = _call(branches, statuses=statuses)
    assert not out["multiverse_complete"]
    assert out["multiverse_findings"] == []
    assert out["multiverse_summary"].startswith("Incomplete")
    assert any("prompt_b_k60" in p for p in out["multiverse_problems"])


def _seed_prompt_folder(ws: Path, name: str, prompt: str) -> Path:
    stages = load_study_stages(ws)
    variant = next(v for v in load_variants(ws) if v.name == name)
    folder = build_variant_folder(ws, variant, stages)
    params = folder / "_data" / "02_extract" / "parameters.yml"
    record = yaml.safe_load(params.read_text())[0]
    record["prompt_variant"] = prompt
    params.write_text(yaml.safe_dump([record], sort_keys=False))
    primary_phrases = ws / "_data" / "corpus" / "phrases.parquet"
    for rel in REUSE_PATHS:
        path = folder / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith("phrases.parquet"):
            shutil.copy2(primary_phrases, path)
        else:
            path.write_bytes(b"prompt-store-" + name.encode() + b"-" + rel.encode())
    return folder


@pytest.mark.parametrize("name,source,prompt,k", [
    ("prompt_b_k60", "prompt_b", "B_broader", 60),
    ("prompt_c_k90", "prompt_c", "C_no_decon", 90),
    ("prompt_b_k105", "prompt_b", "B_broader", 105),
    ("prompt_c_k105", "prompt_c", "C_no_decon", 105),
])
def test_combined_folder_reuses_the_prompt_store_and_opens_cluster_without_llm(
    tmp_path, monkeypatch, name, source, prompt, k
):
    ws = _stage_workspace(tmp_path)
    (ws / "_data" / "10_multiverse").mkdir(parents=True, exist_ok=True)
    (ws / "_data" / "10_multiverse" / "variants.yml").write_text(
        (ROOT / "_data" / "10_multiverse" / "variants.yml").read_text()
    )
    _seed_prompt_folder(ws, source, prompt)
    folder = reuse_prompt_grain(ws, name, build=True)

    extract = yaml.safe_load((folder / "_data" / "02_extract" / "parameters.yml").read_text())[0]
    cluster = yaml.safe_load((folder / "_data" / "03_cluster" / "parameters.yml").read_text())[0]
    assert extract["prompt_variant"] == prompt
    assert cluster["n_vq"] == k

    phrases = folder / "_data" / "corpus" / "phrases.parquet"
    assert phrases.is_symlink()
    assert phrases.resolve() == (ws / "_variants" / source / "_data" / "corpus" / "phrases.parquet").resolve()
    primary_phrases = ws / "_data" / "corpus" / "phrases.parquet"
    assert phrases.resolve() != primary_phrases.resolve()

    monkeypatch.chdir(folder)
    cdf = open_stage_reviewer(
        folder / "03_cluster.md",
        folder,
        compute_profile="development",
    )._data
    assert cdf.get_value_column("n_vq") == k
    assert cdf.get_value_column("prompt_variant") == prompt
    shutil.rmtree(folder)
    shutil.rmtree(ws / "_variants" / source)


def test_second_reuse_does_not_stale_an_already_clustered_folder(tmp_path):
    ws = _stage_workspace(tmp_path)
    (ws / "_data" / "10_multiverse").mkdir(parents=True, exist_ok=True)
    (ws / "_data" / "10_multiverse" / "variants.yml").write_text(
        (ROOT / "_data" / "10_multiverse" / "variants.yml").read_text()
    )
    _seed_prompt_folder(ws, "prompt_b", "B_broader")
    folder = reuse_prompt_grain(ws, "prompt_b_k60", build=True)
    hashes = {
        "03_cluster.md": "cluster-page",
        "_data/03_cluster/parameters.yml": "cluster-params",
    }

    assert record_stage_inputs(
        folder, "03_cluster", "test-cluster", hashes, refreshed=True
    )
    reuse_prompt_grain(ws, "prompt_b_k60", build=False)
    manifest = yaml.safe_load((folder / "variant.yml").read_text())
    assert "stale" not in manifest["stage_inputs"]["03_cluster"]
    shutil.rmtree(folder)
    shutil.rmtree(ws / "_variants" / "prompt_b")


def test_k_only_folder_still_shares_the_primary_extracts(tmp_path, monkeypatch):
    ws = _stage_workspace(tmp_path)
    (ws / "_data" / "10_multiverse").mkdir(parents=True, exist_ok=True)
    (ws / "_data" / "10_multiverse" / "variants.yml").write_text(
        (ROOT / "_data" / "10_multiverse" / "variants.yml").read_text()
    )
    stages = load_study_stages(ws)
    for name, k in (("k60", 60), ("k105", 105)):
        variant = next(v for v in load_variants(ws) if v.name == name)
        folder = build_variant_folder(ws, variant, stages)
        phrases = folder / "_data" / "corpus" / "phrases.parquet"
        assert phrases.is_symlink()
        assert phrases.resolve() == (ws / "_data" / "corpus" / "phrases.parquet").resolve()
        extracts = folder / "_data" / "corpus" / "extracts.parquet"
        if (ws / "_data" / "corpus" / "extracts.parquet").exists():
            assert extracts.is_symlink()
            assert extracts.resolve() == (ws / "_data" / "corpus" / "extracts.parquet").resolve()
        monkeypatch.chdir(folder)
        cdf = open_stage_reviewer(
            folder / "03_cluster.md",
            folder,
            compute_profile="development",
        )._data
        assert cdf.get_value_column("prompt_variant") == "A_current"
        assert cdf.get_value_column("n_vq") == k
        shutil.rmtree(folder)
