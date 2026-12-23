"""scripts/reparse_extracts.py repairs extracts made before tech_words was applied."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import reparse_extracts as rx  # noqa: E402
from _compute.extract import llm_extract_variant  # noqa: E402

PARAMS = yaml.safe_load((ROOT / "_data/02_extract/parameters.yml").read_text())[0]
CONSTANTS = yaml.safe_load((ROOT / "_data/corpus/constants.yml").read_text())[0]
CHUNKS = {
    "u0": {"unit_id": "u0", "doc_id": "d0", "filename": "d0.pdf", "text": "short text"},
    "u1": {"unit_id": "u1", "doc_id": "d1", "filename": "d1.pdf", "text": "x" * 5000},
    "u2": {"unit_id": "u2", "doc_id": "d1", "filename": "d1.pdf", "text": "not extracted"},
}
CONCERNS = "nuclear waste storage risk\nloss of public trust\nrobots replacing human workers"


def _old(phrases, kind, unit):
    return [
        {"phrase": p, "kind": kind, "chunk_id": unit, "phrase_id": f"{unit}:{kind}:{i}"}
        for i, p in enumerate(phrases)
    ]


def _extracts():
    rows = []
    for unit in ("u0", "u1"):
        rows.append(
            {
                "unit_id": unit,
                "concern_payload": json.dumps({"concern": CONCERNS}),
                "concern_phrases": _old(CONCERNS.splitlines(), "concern", unit),
                "benefit_payload": json.dumps({"benefit": "NO_BENEFIT"}),
                "benefit_phrases": [],
                "extract_notes": "keep me",
            }
        )
    rows.append({"unit_id": "u2"})
    return pd.DataFrame(rows)


def _run(df=None, **kwargs):
    kwargs.setdefault("variant", "A_current")
    return rx.reparse(_extracts() if df is None else df, CHUNKS, PARAMS, CONSTANTS, **kwargs)


def _phrases(cell):
    return [p["phrase"] for p in cell]


def test_drops_technology_phrases_and_updates_counts():
    out, report = _run()
    assert _phrases(out.concern_phrases[0]) == ["loss of public trust"]
    assert out.n_concerns[0] == 1 and bool(out.has_concerns[0])
    assert out.n_benefits[0] == 0 and not bool(out.has_benefits[0])
    assert out.extract_notes[0] == "keep me"
    assert report["concerns"] == {"before": 6, "after": 2}


def test_matches_a_fresh_extraction():
    out, _ = _run()
    _, fresh, n, has = llm_extract_variant(
        CHUNKS["u0"]["text"],
        **{f"prompt_{v}": PARAMS[f"concern_prompt_{v}"] for v in rx.PROMPT_VARIANTS},
        kinds=["concern"], chunk_id="u0", doc_id="d0", filename="d0.pdf",
        min_words=3, max_words=10, tech_words=PARAMS["tech_words"], char_cap=8000,
        sentinel_concern="NO_CONCERN", complete=lambda *a, **k: CONCERNS,
    )
    assert out.concern_phrases[0] == fresh
    assert (out.n_concerns[0], bool(out.has_concerns[0])) == (n, has)


def test_variant_c_keeps_technology_phrases():
    out, _ = _run(variant="C_no_decon")
    assert _phrases(out.concern_phrases[0]) == CONCERNS.splitlines()


def test_unextracted_units_stay_missing():
    out, _ = _run()
    assert pd.isna(out.n_concerns[2]) and pd.isna(out.has_concerns[2])
    assert rx.stored_reply(out.concern_payload[2], "concern") is None


def test_long_units_are_reported_and_cleared_only_on_request():
    out, report = _run()
    assert report["long_units"] == {"u1"}
    assert rx.stored_reply(out.concern_payload[1], "concern") == CONCERNS
    cleared, _ = _run(clear_long=True)
    assert cleared.concern_payload[1] is None and cleared.benefit_payload[1] is None
    assert pd.isna(cleared.n_concerns[1])
    assert cleared.concern_payload[0] is not None


def test_is_idempotent_and_leaves_input_alone():
    df = _extracts()
    once, _ = _run(df)
    assert len(df.concern_phrases[0]) == 3
    twice, _ = _run(once)
    pd.testing.assert_frame_equal(once, twice)


def test_refuses_mismatched_stores():
    df = _extracts()
    df.loc[0, "unit_id"] = "gone"
    with pytest.raises(ValueError, match="do not match"):
        _run(df)


def test_command_reports_by_default_and_backs_up_on_write(tmp_path, capsys):
    corpus = tmp_path / "_data/corpus"
    corpus.mkdir(parents=True)
    for sub in ("02_extract", "02_embed"):
        (tmp_path / "_data" / sub).mkdir()
    (tmp_path / "_data/02_extract/parameters.yml").write_text(yaml.safe_dump([PARAMS]))
    (corpus / "constants.yml").write_text(yaml.safe_dump([CONSTANTS]))
    (corpus / "chunks.yml").write_text(yaml.safe_dump(list(CHUNKS.values())))
    (tmp_path / "_data/02_embed/_embed_cache.parquet").write_bytes(b"old")
    path = corpus / "extracts.parquet"
    _extracts().to_parquet(path)
    original = path.read_bytes()

    assert rx.main(["--root", str(tmp_path)]) == 0
    assert path.read_bytes() == original
    assert "nothing written" in capsys.readouterr().out

    assert rx.main(["--root", str(tmp_path), "--write"]) == 0
    saved = pd.read_parquet(path)
    assert _phrases(saved.concern_phrases[0]) == ["loss of public trust"]
    backups = list(corpus.glob("extracts.before-reparse-*.parquet"))
    assert [b.read_bytes() for b in backups] == [original]
    assert "_embed_cache.parquet" in capsys.readouterr().out
