"""CIP-0002 regression tests: embed field split, fingerprint lens arms, and strict extract args."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from _compute.embed import check_embed_out_of_date
from _compute.extract import llm_extract_variant
from _compute.fingerprint import ai_fingerprint_views, compute_ai_fingerprint
from _compute.lenses import ppca_lens_soft_weights
from analysis.embed_sync import (
    embed_unit_out_of_date,
    migrate_embed_cache_frame,
    reconcile_unit_embedded_phrases,
)
from analysis.fingerprint import VALID_SIGMA2_RULES, select_lens_arm
from tests.test_dataflow_architecture import _finish_embed, _open_reviewer, _stage_workspace

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Task 1: Embed field split & cache migration
# ---------------------------------------------------------------------------


def test_embed_sync_helpers_detect_drift_and_preserve_matching_vectors():
    ext = [
        {"phrase_id": "c0", "phrase": "opaque automated decisions", "kind": "concern"},
        {"phrase_id": "b0", "phrase": "faster diagnostic triage", "kind": "benefit"},
    ]
    cached_same = [
        {
            "phrase_id": "c0",
            "phrase": "opaque automated decisions",
            "kind": "concern",
            "embedding": [0.6, 0.8],
        },
        {
            "phrase_id": "b0",
            "phrase": "faster diagnostic triage",
            "kind": "benefit",
            "embedding": [0.8, 0.6],
        },
    ]
    assert embed_unit_out_of_date(ext, cached_same) is False
    assert check_embed_out_of_date(extraction_phrases=ext, embedded_phrases=cached_same) is False

    # Empty unit on both sides is up to date.
    assert embed_unit_out_of_date([], []) is False
    assert check_embed_out_of_date(extraction_phrases=[], embedded_phrases=[]) is False

    # Edited upstream phrase + one removed + one new: matching phrase keeps vector, unit marked stale.
    ext_updated = [
        {"phrase_id": "c0", "phrase": "opaque automated decisions", "kind": "concern"},
        {"phrase_id": "c1", "phrase": "unequal access to services", "kind": "concern"},
    ]
    assert embed_unit_out_of_date(ext_updated, cached_same) is True
    reconciled, stats = reconcile_unit_embedded_phrases(ext_updated, cached_same)
    assert stats == {"reused": 1, "missing": 1, "cached_before": 2}
    assert embed_unit_out_of_date(ext_updated, reconciled) is True
    assert len(reconciled) == 2
    assert reconciled[0]["phrase"] == "opaque automated decisions"
    assert reconciled[0]["embedding"] == [0.6, 0.8]
    assert reconciled[1]["phrase"] == "unequal access to services"
    assert "embedding" not in reconciled[1]


def test_migrate_embed_cache_frame_and_cli_script(tmp_path):
    extracts = pd.DataFrame(
        [
            {
                "unit_id": "u1",
                "concern_phrases": [{"phrase_id": "c1", "phrase": "keep me", "kind": "concern"}],
                "benefit_phrases": [{"phrase_id": "b1", "phrase": "brand new", "kind": "benefit"}],
            },
            {
                "unit_id": "u2",
                "concern_phrases": [{"phrase_id": "c2", "phrase": "already embedded", "kind": "concern"}],
                "benefit_phrases": [],
            },
        ]
    )
    legacy_cache = pd.DataFrame(
        [
            {
                "unit_id": "u1",
                "extraction_phrases": [
                    {"phrase_id": "c1", "phrase": "keep me", "kind": "concern", "embedding": [1.0, 0.0]},
                    {"phrase_id": "old", "phrase": "filtered tech phrase", "kind": "concern", "embedding": [0.0, 1.0]},
                ],
                "embed_notes": "note-1",
            },
            {
                "unit_id": "u2",
                "extraction_phrases": [
                    {"phrase_id": "c2", "phrase": "already embedded", "kind": "concern", "embedding": [0.0, 1.0]},
                ],
                "embed_notes": "",
            },
        ]
    )

    migrated, report = migrate_embed_cache_frame(extracts, legacy_cache)
    assert "embedded_phrases" in migrated.columns
    assert "extraction_phrases" not in migrated.columns
    assert report["units"] == 2
    assert report["units_out_of_date"] == 1
    assert report["vectors_reused"] == 2
    assert report["phrases_needing_embed"] == 1
    assert report["legacy_column_migrated"] is True

    by_uid = migrated.set_index("unit_id")
    assert bool(by_uid.loc["u1", "refresh_embed"]) is True
    assert bool(by_uid.loc["u2", "refresh_embed"]) is False
    u1_emb = by_uid.loc["u1", "embedded_phrases"]
    assert [p["phrase"] for p in u1_emb] == ["keep me", "brand new"]
    assert u1_emb[0]["embedding"] == [1.0, 0.0]
    assert "embedding" not in u1_emb[1]

    # Exercise CLI script in dry-run and --write modes against a temp study layout.
    ext_dir = tmp_path / "_data" / "corpus"
    cache_dir = tmp_path / "_data" / "02_embed"
    ext_dir.mkdir(parents=True)
    cache_dir.mkdir(parents=True)
    ext_path = ext_dir / "extracts.parquet"
    cache_path = cache_dir / "_embed_cache.parquet"
    extracts.to_parquet(ext_path, index=False)
    legacy_cache.to_parquet(cache_path, index=False)

    dry = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "migrate_embed_cache.py"),
            "--root",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Report only; nothing written." in dry.stdout
    assert "extraction_phrases" in pd.read_parquet(cache_path).columns

    wet = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "migrate_embed_cache.py"),
            "--root",
            str(tmp_path),
            "--write",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Wrote" in wet.stdout
    backups = list(cache_dir.glob("_embed_cache.before-migrate-*.parquet"))
    assert len(backups) == 1
    on_disk = pd.read_parquet(cache_path)
    assert "embedded_phrases" in on_disk.columns
    assert "extraction_phrases" not in on_disk.columns


def test_embed_stage_propagates_upstream_edits_without_cache_shadowing(tmp_path, monkeypatch):
    ws = _stage_workspace(tmp_path)
    monkeypatch.chdir(ws)

    # Seed chunks.yml via 00_fetch + 01_chunk.
    rev_00 = _open_reviewer(ws, "00_fetch")
    rev_00.save_flows()

    rev_01 = _open_reviewer(ws, "01_chunk")
    cdf_01 = rev_01._data
    rev_01.set_index("2024_DSITCDEI_TrackerWave4")
    cdf_01.set_value_column(
        [
            {
                "unit_id": "u_ai",
                "text": "Public trust and algorithmic accountability matter.",
                "chunk_index": 0,
                "word_count": 6,
                "segment_strategy": "pub_dialogue.v1",
                "aspect": "body_chunks",
            }
        ],
        "units",
    )
    rev_01.set_index("2006_EA_Nanotechnology_and_Environment")
    cdf_01.set_value_column(
        [
            {
                "unit_id": "u_nano",
                "text": "Environmental monitoring can detect hazards early.",
                "chunk_index": 0,
                "word_count": 6,
                "segment_strategy": "pub_dialogue.v1",
                "aspect": "body_chunks",
            }
        ],
        "units",
    )
    rev_01.save_flows()

    # Populate 02_extract and save extracts.parquet.
    rev_02 = _open_reviewer(ws, "02_extract")
    cdf_02 = rev_02._data
    rev_02.set_index("u_ai")
    cdf_02.set_value_column(
        [{"phrase_id": "c_ai_1", "phrase": "opaque automated decisions", "kind": "concern"}],
        "concern_phrases",
    )
    cdf_02.set_value_column([], "benefit_phrases")
    rev_02.set_index("u_nano")
    cdf_02.set_value_column([], "concern_phrases")
    cdf_02.set_value_column(
        [{"phrase_id": "b_nano_1", "phrase": "early hazard detection", "kind": "benefit"}],
        "benefit_phrases",
    )
    rev_02.save_flows()

    # First open of 02_embed: both units have phrases and no embeddings -> refresh_embed True.
    rev_emb1 = _open_reviewer(ws, "02_embed")
    cdf_emb1 = rev_emb1._data
    for uid, vec in (("u_ai", [1.0, 0.0]), ("u_nano", [0.0, 1.0])):
        rev_emb1.set_index(uid)
        assert bool(cdf_emb1.get_value_column("refresh_embed")) is True
        offered = list(cdf_emb1.get_value_column("extraction_phrases") or [])
        assert len(offered) == 1
        cdf_emb1.set_value_column([{**offered[0], "embedding": vec}], "embedded_phrases")
        _finish_embed(rev_emb1)
        cdf_emb1.set_value_column(False, "refresh_embed")
    rev_emb1.save_flows()

    cache_disk = pd.read_parquet(ws / "_data" / "02_embed" / "_embed_cache.parquet")
    assert "embedded_phrases" in cache_disk.columns
    assert "extraction_phrases" not in cache_disk.columns

    phrases_v1 = pd.read_parquet(ws / "_data" / "corpus" / "phrases.parquet")
    assert set(phrases_v1["phrase"]) == {"opaque automated decisions", "early hazard detection"}

    # Reopening 02_embed with nothing changed upstream preserves vectors and keeps refresh_embed False.
    rev_emb2 = _open_reviewer(ws, "02_embed")
    cdf_emb2 = rev_emb2._data
    for uid in ("u_ai", "u_nano"):
        rev_emb2.set_index(uid)
        assert bool(cdf_emb2.get_value_column("refresh_embed")) is False
        emb = list(cdf_emb2.get_value_column("embedded_phrases") or [])
        assert len(emb) == 1 and "embedding" in emb[0]

    # Now mutate u_ai upstream in 02_extract and save extracts.parquet!
    rev_02b = _open_reviewer(ws, "02_extract")
    cdf_02b = rev_02b._data
    rev_02b.set_index("u_ai")
    cdf_02b.set_value_column(
        [{"phrase_id": "c_ai_2", "phrase": "unaccountable public sector scoring", "kind": "concern"}],
        "concern_phrases",
    )
    rev_02b.save_flows()

    # Reopen 02_embed: u_ai MUST see the new extraction_phrases (not shadowed by cache)
    # and MUST be flagged refresh_embed=True, while u_nano stays refresh_embed=False!
    rev_emb3 = _open_reviewer(ws, "02_embed")
    cdf_emb3 = rev_emb3._data
    rev_emb3.set_index("u_nano")
    assert bool(cdf_emb3.get_value_column("refresh_embed")) is False

    rev_emb3.set_index("u_ai")
    offered_ai = list(cdf_emb3.get_value_column("extraction_phrases") or [])
    assert [p["phrase"] for p in offered_ai] == ["unaccountable public sector scoring"]
    assert bool(cdf_emb3.get_value_column("refresh_embed")) is True

    # Re-embed u_ai and save -> phrases.parquet updates cleanly!
    cdf_emb3.set_value_column(
        [{**offered_ai[0], "embedding": [0.6, 0.8]}],
        "embedded_phrases",
    )
    _finish_embed(rev_emb3)
    cdf_emb3.set_value_column(False, "refresh_embed")
    rev_emb3.save_flows()

    phrases_v2 = pd.read_parquet(ws / "_data" / "corpus" / "phrases.parquet")
    assert set(phrases_v2["phrase"]) == {
        "unaccountable public sector scoring",
        "early hazard detection",
    }


# ---------------------------------------------------------------------------
# Task 2: Fingerprint lens-run & sigma2-rule arm selection
# ---------------------------------------------------------------------------


def test_ppca_lens_soft_weights_emits_lens_arm_names_and_all_24_arms_work():
    rng = np.random.default_rng(7)
    n_k, dim = 6, 4
    c_cent = rng.normal(size=(n_k, dim))
    b_cent = rng.normal(size=(n_k, dim))

    def _make_runs(prefix: str) -> list[dict]:
        runs = []
        for r in range(1, 6):
            names = [f"{prefix}_r{r}_L0", f"{prefix}_r{r}_L1", f"{prefix}_r{r}_L2"]
            mapping = {
                n: {
                    "description": n,
                    "cluster_ids": [cid for cid in range(n_k) if (cid + r) % 3 == j],
                }
                for j, n in enumerate(names)
            }
            runs.append(mapping)
        return runs

    c_head = {
        f"c_canon_{j}": {
            "description": "",
            "cluster_ids": [cid for cid in range(n_k) if cid % 3 == j],
        }
        for j in range(3)
    }
    b_head = {
        f"b_canon_{j}": {
            "description": "",
            "cluster_ids": [cid for cid in range(n_k) if cid % 3 == j],
        }
        for j in range(3)
    }
    c_runs = _make_runs("C")
    b_runs = _make_runs("B")

    ppca_out = ppca_lens_soft_weights(
        concern_centroids=c_cent.tolist(),
        benefit_centroids=b_cent.tolist(),
        concern_lens_runs=c_runs,
        benefit_lens_runs=b_runs,
        concern_lens_headline=c_head,
        benefit_lens_headline=b_head,
        sigma2_rules="constrained,harder,softer,hard",
    )
    assert set(ppca_out["lens_arm_names"].keys()) == {"concern", "benefit"}
    assert set(ppca_out["lens_arm_names"]["concern"].keys()) == {f"run{r}" for r in range(6)}

    # Synthetic phrase-level inputs for compute_ai_fingerprint.
    doc_ids = ["d_ai_1", "d_ai_1", "d_ai_2", "d_ai_2", "d_bio_1", "d_bio_1", "d_nano_1", "d_nano_1"]
    techs = ["AI", "AI", "AI", "AI", "Biotechnology", "Biotechnology", "Nanotechnology", "Nanotechnology"]
    kinds = ["concern", "benefit"] * 4
    cids = [0, 1, 2, 3, 4, 5, 1, 2]
    c_labels = [{"label": f"CL{i}"} for i in range(n_k)]
    b_labels = [{"label": f"BL{i}"} for i in range(n_k)]

    # (lens_run=0, sigma2_rule="constrained") matches positional headline fallback identically.
    fp_arm0 = compute_ai_fingerprint(
        doc_ids=doc_ids,
        technologies=techs,
        kinds=kinds,
        cluster_ids=cids,
        concern_labels=c_labels,
        benefit_labels=b_labels,
        concern_lens_names=ppca_out["concern_lens_names"],
        benefit_lens_names=ppca_out["benefit_lens_names"],
        concern_soft_weights=ppca_out["concern_soft_weights"],
        benefit_soft_weights=ppca_out["benefit_soft_weights"],
        soft_weight_arms=ppca_out["soft_weight_arms"],
        concern_lens_headline=c_head,
        benefit_lens_headline=b_head,
        concern_lens_runs=c_runs,
        benefit_lens_runs=b_runs,
        lens_arm_names=ppca_out["lens_arm_names"],
        lens_run=0,
        sigma2_rule="constrained",
    )
    fp_fallback = compute_ai_fingerprint(
        doc_ids=doc_ids,
        technologies=techs,
        kinds=kinds,
        cluster_ids=cids,
        concern_labels=c_labels,
        benefit_labels=b_labels,
        concern_lens_names=ppca_out["concern_lens_names"],
        benefit_lens_names=ppca_out["benefit_lens_names"],
        concern_soft_weights=ppca_out["concern_soft_weights"],
        benefit_soft_weights=ppca_out["benefit_soft_weights"],
    )
    assert fp_arm0["concern_fingerprint"] == fp_fallback["concern_fingerprint"]
    assert fp_arm0["benefit_fingerprint"] == fp_fallback["benefit_fingerprint"]

    # Sweep all 6 runs (0..5) x 4 sigma2 rules = 24 arms!
    for run_idx in range(6):
        for rule in VALID_SIGMA2_RULES:
            fp = compute_ai_fingerprint(
                doc_ids=doc_ids,
                technologies=techs,
                kinds=kinds,
                cluster_ids=cids,
                concern_labels=c_labels,
                benefit_labels=b_labels,
                soft_weight_arms=ppca_out["soft_weight_arms"],
                lens_arm_names=ppca_out["lens_arm_names"],
                lens_run=run_idx,
                sigma2_rule=rule,
            )
            assert fp["fingerprint_parameters_used"]["lens_run"] == run_idx
            assert fp["fingerprint_parameters_used"]["sigma2_rule"] == rule
            for knd in ("concern_fingerprint", "benefit_fingerprint"):
                names = fp[knd]["lens_names"]
                gaps = fp[knd]["lens_gaps_pp"]["technology_weighted"]
                assert len(names) == 3
                assert len(gaps) == 3
                assert np.all(np.isfinite(gaps))
            if run_idx >= 1:
                assert fp["concern_fingerprint"]["lens_names"] == [f"C_r{run_idx}_L{j}" for j in range(3)]

    # Single non-default baseline ("pooled") renders non-zero shares in ai_fingerprint_views.
    fp_pooled = compute_ai_fingerprint(
        doc_ids=doc_ids,
        technologies=techs,
        kinds=kinds,
        cluster_ids=cids,
        concern_labels=c_labels,
        benefit_labels=b_labels,
        soft_weight_arms=ppca_out["soft_weight_arms"],
        lens_arm_names=ppca_out["lens_arm_names"],
        baselines="pooled",
        lens_run=2,
        sigma2_rule="hard",
    )
    views_pooled = ai_fingerprint_views(
        concern_labels=c_labels,
        benefit_labels=b_labels,
        concern_fingerprint=fp_pooled["concern_fingerprint"],
        benefit_fingerprint=fp_pooled["benefit_fingerprint"],
    )
    assert sum(r["ai_pct"] for r in views_pooled["concern_lens_gap_table"]) > 0.0

    # Invalid lens_run or sigma2_rule raises ValueError.
    with pytest.raises(ValueError, match="sigma2_rule"):
        select_lens_arm("concern", lens_run=0, sigma2_rule="bogus", soft_weight_arms=ppca_out["soft_weight_arms"])
    with pytest.raises(ValueError, match="lens_run"):
        select_lens_arm("concern", lens_run=-1, sigma2_rule="constrained", soft_weight_arms=ppca_out["soft_weight_arms"])
    with pytest.raises(ValueError, match="has no arm"):
        select_lens_arm("concern", lens_run=99, sigma2_rule="constrained", soft_weight_arms=ppca_out["soft_weight_arms"])


@pytest.mark.skipif(
    not (ROOT / "_data/corpus/lenses.yml").exists(),
    reason="Corpus lenses.yml artefact not present",
)
def test_select_lens_arm_against_corpus_lenses_yml():
    lenses_raw = yaml.safe_load((ROOT / "_data/corpus/lenses.yml").read_text(encoding="utf-8"))
    row = lenses_raw[0] if isinstance(lenses_raw, list) else lenses_raw
    for kind in ("concern", "benefit"):
        for run_idx in range(6):
            for rule in VALID_SIGMA2_RULES:
                names, w = select_lens_arm(
                    kind,
                    lens_run=run_idx,
                    sigma2_rule=rule,
                    soft_weight_arms=row["soft_weight_arms"],
                    lens_headline=row[f"{kind}_lens_headline"],
                    lens_runs=row[f"{kind}_lens_runs"],
                    lens_arm_names=row.get("lens_arm_names"),
                    fallback_names=row[f"{kind}_lens_names"],
                    fallback_weights=row[f"{kind}_soft_weights"],
                )
                assert w.ndim == 2
                assert w.shape[1] == len(names)
                assert np.all(np.isfinite(w))
                assert np.allclose(w.sum(axis=1), 1.0, atol=1e-6)


# ---------------------------------------------------------------------------
# Task 4: Explicit max_items & strict kwarg rejection on llm_extract_variant
# ---------------------------------------------------------------------------


def test_llm_extract_variant_honours_max_items_and_rejects_unknown_kwargs():
    raw_5 = "\n".join(
        f"public safety concern number {i}" for i in range(1, 6)
    )
    _, out_3, n_3, has_3 = llm_extract_variant(
        "Substantive dialogue excerpt on public safety.",
        chunk_id="doc::c0001",
        doc_id="doc.pdf",
        filename="doc",
        kinds=["concern"],
        prompt_variant="A_current",
        prompt_A_current="Extract concerns: {text}",
        sentinel_concern="NO_CONCERN",
        max_items=3,
        complete=lambda prompt, **kw: raw_5,
    )
    assert len(out_3) == 3
    assert n_3 == 3
    assert has_3 is True

    _, out_5, n_5, has_5 = llm_extract_variant(
        "Substantive dialogue excerpt on public safety.",
        chunk_id="doc::c0001",
        doc_id="doc.pdf",
        filename="doc",
        kinds=["concern"],
        prompt_variant="A_current",
        prompt_A_current="Extract concerns: {text}",
        sentinel_concern="NO_CONCERN",
        max_items=8,
        complete=lambda prompt, **kw: raw_5,
    )
    assert len(out_5) == 5
    assert n_5 == 5
    assert has_5 is True

    # Unknown kwargs raise TypeError on both non-empty and blank text.
    with pytest.raises(TypeError, match="unexpected keyword argument"):
        llm_extract_variant(
            "Some text",
            chunk_id="doc::c0001",
            kinds=["concern"],
            prompt_A_current="Extract concerns: {text}",
            technology="AI",
            complete=lambda prompt, **kw: "NO_CONCERN",
        )
    with pytest.raises(TypeError, match="unexpected keyword argument"):
        llm_extract_variant(
            "",
            chunk_id="doc::c0001",
            kinds=["concern"],
            prompt_A_current="Extract concerns: {text}",
            year=2024,
        )
