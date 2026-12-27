"""CIP-0003 Stage 2: the four multiverse variants (referia CIP-002F variant folders)."""

from __future__ import annotations

import shutil

import pytest
import yaml

from referia.assess.variants import (
    build_variant_folder,
    check_variants,
    first_changed_stage,
    load_study_stages,
    load_variants,
    owned_stages,
)
from referia.assess.pipeline_run import open_stage_reviewer
from referia.assess.snapshots import git_ignores

from tests.test_dataflow_architecture import ROOT, _stage_workspace

EXPECTED = {
    "k60": ("03_cluster", "n_vq", 60),
    "k90": ("03_cluster", "n_vq", 90),
    "prompt_b": ("02_extract", "prompt_variant", "B_broader"),
    "prompt_c": ("02_extract", "prompt_variant", "C_no_decon"),
}


def test_study_declares_the_four_variants():
    stages = load_study_stages(ROOT)
    variants = load_variants(ROOT)
    check_variants(stages, variants)
    names = [v.name for v in variants]
    assert names[:1] == ["k60"]
    by_name = {v.name: v for v in variants}
    for name in EXPECTED:
        assert name in by_name
    for name, (stage, param, value) in EXPECTED.items():
        v = by_name[name]
        assert v.set == {stage: {param: value}}
        assert first_changed_stage(stages, v) == stage
        owned = owned_stages(stages, v)
        # Runs stop at 10_arms. A stage owned after it would never run, and the
        # variant would never be current.
        assert owned[0] == stage and owned[-1] == "10_arms"
        assert not {"09_prompt_sensitivity", "10_multiverse", "11_corpus_sensitivity"} & set(owned)
    assert git_ignores(ROOT, "_variants/k60/variant.yml") is True


def test_grid_is_not_also_declared_in_multiverse_parameters():
    records = yaml.safe_load((ROOT / "_data" / "10_multiverse" / "parameters.yml").read_text())
    for record in records:
        assert "ks" not in record and "prompts_at_k75" not in record
    page = (ROOT / "10_multiverse.md").read_text()
    assert "field: ks" not in page and "field: prompts_at_k75" not in page


@pytest.mark.parametrize("name", list(EXPECTED))
def test_variant_folder_resolves_its_first_stage_without_llm(tmp_path, monkeypatch, name):
    ws = _stage_workspace(tmp_path)
    (ws / "_data" / "10_multiverse" / "variants.yml").write_text(
        (ROOT / "_data" / "10_multiverse" / "variants.yml").read_text()
    )
    stages = load_study_stages(ws)
    variant = next(v for v in load_variants(ws) if v.name == name)
    folder = build_variant_folder(ws, variant, stages)
    stage, param, value = EXPECTED[name]

    params = folder / "_data" / stage / "parameters.yml"
    assert not params.is_symlink()
    record = yaml.safe_load(params.read_text())[0]
    assert record[param] == value
    assert (folder / f"{stage}.md").is_symlink()
    upstream = folder / "_data" / "corpus" / ("phrases.parquet" if stage == "03_cluster" else "chunks.yml")
    assert upstream.is_symlink()

    monkeypatch.chdir(folder)
    cdf = open_stage_reviewer(
        folder / f"{stage}.md",
        folder,
        compute_profile="development",
    )._data
    assert cdf.get_value_column(param) == value
    if stage == "03_cluster":
        # Inherited from 02_extract through 02_embed: unchanged primary value.
        assert cdf.get_value_column("prompt_variant") == "A_current"

    primary = yaml.safe_load((ws / "_data" / stage / "parameters.yml").read_text())[0]
    assert primary[param] != value
    shutil.rmtree(folder)
