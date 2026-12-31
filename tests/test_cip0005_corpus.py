"""CIP-0005: roster, labels, the review spreadsheet, and chunks tied to their files."""

from __future__ import annotations

import gzip
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest
import yaml

from _compute import (
    check_embed_out_of_date,
    check_source_current,
    select_current_phrases,
    segment_source,
)
from analysis.metadata_sheet import compare_sheet, sheet_rows
from analysis.unit_update import summary_by_report, units_to_keep
from tests.test_dataflow_architecture import _frontmatter, _open_reviewer, _stage_workspace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SOURCES = yaml.safe_load((ROOT / "_data/corpus/sources.yml").read_text())
WEB_REPORT = "2024_DSITCDEI_TrackerWave4"

LABELS = {
    "AI": 24,
    "Data and digital technologies": 19,
    "Genetic and biotechnologies": 14,
    "Nanotechnology": 4,
    "Climate technologies": 3,
    "Nuclear": 3,
    "Science and research": 2,
    "Drones": 1,
    "Neuraltech": 1,
    "Quantum": 1,
    "Road transport": 1,
}


def test_roster_and_label_counts_match_the_cip():
    names = [s["Name"] for s in SOURCES]
    assert len(names) == len(set(names)) == 73
    assert Counter(s["seed_technology"] for s in SOURCES) == LABELS
    assert not any("seed_technology_data_split" in s for s in SOURCES)


def test_extract_page_filters_offer_every_label():
    offered = next(f for f in _frontmatter("02_extract")["filters"] if f["field"] == "technology")["values"]
    assert set(offered) == set(LABELS)


def test_a_label_or_year_changed_in_sources_reaches_the_metadata(tmp_path, monkeypatch):
    ws = _stage_workspace(tmp_path)
    monkeypatch.chdir(ws)
    path = ws / "_data/corpus/sources.yml"
    sources = yaml.safe_load(path.read_text())
    target = next(s for s in sources if s["Name"] == WEB_REPORT)
    target["seed_technology"], target["seed_year"] = "Nuclear", 1999
    path.write_text(yaml.safe_dump(sources, sort_keys=False))
    rev = _open_reviewer(ws, "00_fetch")
    rev.set_index(WEB_REPORT)
    rev.save_flows()
    meta = {m["Name"]: m for m in yaml.safe_load((ws / "_data/corpus/corpus_metadata.yml").read_text())}
    assert (meta[WEB_REPORT]["technology"], meta[WEB_REPORT]["year"]) == ("Nuclear", 1999)


# --- review spreadsheet -----------------------------------------------------


def test_an_exported_sheet_passes_the_check(tmp_path, capsys):
    import check_metadata_sheet as cli

    sheet = tmp_path / "review.xlsx"
    assert cli.main(["export", str(sheet)]) == 0
    assert cli.main(["check", str(sheet)]) == 0
    assert "All 73 reports agree" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="already exists"):
        cli.main(["export", str(sheet)])


@pytest.mark.parametrize(
    "change,problem",
    [
        (lambda r: [(r[0][0], "Quantum", r[0][2]), *r[1:]], "technology is 'Quantum'"),
        (lambda r: [(r[0][0], r[0][1], 1999), *r[1:]], "year is 1999"),
        (lambda r: r[1:], "missing from the spreadsheet"),
        (lambda r: [*r, ("2030_New.pdf", "AI", 2030)], "2030_New: not in sources.yml"),
        (lambda r: [*r, r[0]], "appears more than once"),
        (lambda r: [(r[0][0], None, r[0][2]), *r[1:]], "technology is ''"),
    ],
)
def test_the_sheet_check_names_every_difference(change, problem):
    problems = compare_sheet(change(sheet_rows(SOURCES)), SOURCES)
    assert len(problems) == 1 and problem in problems[0]


# --- chunks tied to their files ---------------------------------------------


def _markdown(topic: str) -> str:
    para = " ".join([f"Participants discussed the benefits and concerns of {topic}."] * 8)
    return "# Report\n\n" + "\n\n".join(f"{para} Point {i}." for i in range(4))


def test_a_replaced_file_is_not_current(tmp_path):
    (tmp_path / "html").mkdir()
    path = tmp_path / "html/r.md"
    path.write_text(_markdown("drones"))
    out = segment_source("html/r.md", reader="markdown", root=str(tmp_path))
    assert out["units"] and len(out["source_sha256"]) == 64
    row = dict(name="r", filename="html/r.md", kind="html", root=str(tmp_path))
    now = check_source_current(**row, source_sha256=out["source_sha256"])
    assert now == {"source_current": True, "refresh_segment": False}
    # A tick made by hand survives the check.
    assert check_source_current(**row, source_sha256=out["source_sha256"], refresh_segment=True)["refresh_segment"]
    path.write_text(_markdown("nuclear waste"))
    stale = {"source_current": False, "refresh_segment": True}
    assert check_source_current(**row, source_sha256=out["source_sha256"]) == stale
    assert check_source_current(**row, source_sha256=None) == stale


def _run_chunk_stage(ws: Path) -> list[dict]:
    """Press 01_chunk's ``execute`` buttons as ``referia run`` does, and save."""
    from referia.assess.runner import run_populate_all_rows

    rev = _open_reviewer(ws, "01_chunk")
    specs = list(rev.resolve_execute_specs())
    assert [s["field"] for s in specs] == ["_segment"]
    for spec in specs:
        assert not run_populate_all_rows(rev, spec["field"], spec).failures
    rev.save_flows()
    return yaml.safe_load((ws / "_data/corpus/chunks.yml").read_text())


def _chunk_checks(ws: Path) -> dict[str, bool]:
    from referia.assess.stage_checks import evaluate_check, parse_checks

    checks = parse_checks(_frontmatter("01_chunk")["checks"])
    return {c.name: evaluate_check(c, ws)["passed"] for c in checks}


def test_a_run_segments_missing_reports_and_replaces_text_from_an_old_file(tmp_path, monkeypatch):
    ws = _stage_workspace(tmp_path)
    monkeypatch.chdir(ws)
    path = ws / "_data/corpus/sources.yml"
    path.write_text(yaml.safe_dump([s for s in SOURCES if s["Name"] == WEB_REPORT]))
    (ws / "_data/corpus/chunks.yml").unlink()
    meta = ws / "_data/corpus/corpus_metadata.yml"
    meta.write_text(yaml.safe_dump([m for m in yaml.safe_load(meta.read_text()) if m["Name"] == WEB_REPORT]))
    report = ws / f"files/html/{WEB_REPORT}.md"

    report.write_text(_markdown("drones"))
    first = _run_chunk_stage(ws)
    assert first and all("drones" in c["text"] for c in first)

    report.write_text(_markdown("nuclear waste"))
    second = _run_chunk_stage(ws)
    assert all("nuclear waste" in c["text"] and c["source_current"] for c in second)
    assert {c["source_sha256"] for c in second}.isdisjoint({c["source_sha256"] for c in first})
    passed = _chunk_checks(ws)
    assert passed["chunks not from the current file"] and passed["chunks without a file hash"]

    # Units left from another file, or with no recorded file, fail the stop checks.
    second[0]["source_current"], second[1]["source_sha256"] = False, None
    (ws / "_data/corpus/chunks.yml").write_text(yaml.safe_dump(second))
    failed = _chunk_checks(ws)
    assert not failed["chunks not from the current file"] and not failed["chunks without a file hash"]


# --- clearing superseded units ----------------------------------------------


def test_units_are_kept_only_with_the_same_text():
    stored = {"a.pdf::c0": "same", "a.pdf::c1": "old text", "gone.pdf::c0": "x", "2016_b.pdf::c0": "b"}
    current = {"a.pdf::c0": "same", "a.pdf::c1": "new text", "2006_b.pdf::c0": "b"}
    renames = {"2016_b": "2006_b"}
    keep = units_to_keep(stored, current, renames)
    assert keep == {"a.pdf::c0": "a.pdf::c0", "2016_b.pdf::c0": "2006_b.pdf::c0"}
    rows = {r["report"]: r for r in summary_by_report(stored, keep, current, renames)}
    assert rows["a.pdf"] == {"report": "a.pdf", "stored": 2, "kept": 1, "dropped": 1, "new": 1}
    assert rows["gone.pdf"]["dropped"] == 1 and rows["2006_b.pdf"]["kept"] == 1


def _write_study(study: Path) -> None:
    corpus = study / "_data/corpus"
    names = {"keep": "same", "replaced": "old text", "gone": "x", "2016_b": "b"}
    chunks = [
        {"unit_id": f"{n}.pdf::c0000", "Name": n, "doc_id": f"{n}.pdf", "text": t} for n, t in names.items()
    ]
    ids = pd.DataFrame({"unit_id": [c["unit_id"] for c in chunks]})
    phrases = ids.assign(
        phrase_id=ids.unit_id + "::0",
        Name=list(names),
        embedding=[[0.0, 1.0]] * len(ids),
    )
    for root in (study, study / "_variants/prompt_b"):
        for sub in ("corpus", "01_chunk", "02_extract", "02_embed"):
            (root / "_data" / sub).mkdir(parents=True, exist_ok=True)
        # The identifiers are held again inside each phrase; text naming a report is not one.
        inner = [
            None if n == "keep" else [{"phrase_id": f"{u}:0", "doc_id": f"{n}.pdf", "phrase": "the 2016_b report"}]
            for n, u in zip(names, ids.unit_id)
        ]
        ids.assign(concern_payload="p", concern_phrases=inner).to_parquet(
            root / "_data/corpus/extracts.parquet", index=False
        )
        phrases.to_parquet(root / "_data/corpus/phrases.parquet", index=False)
        ids.to_parquet(root / "_data/02_extract/_extract_cache.parquet", index=False)
        ids.to_parquet(root / "_data/02_embed/_embed_cache.parquet", index=False)
    (corpus / "chunks.yml").write_text(yaml.safe_dump(chunks))
    with gzip.open(study / "_data/01_chunk/_chunk_cache.yml.gz", "wt") as f:
        yaml.safe_dump([{"Name": n, "units": []} for n in names], f)
    # A branch that shares another's store holds a link, which must be left alone.
    linked = study / "_variants/prompt_b_k60/_data/corpus"
    linked.mkdir(parents=True)
    (linked / "extracts.parquet").symlink_to(study / "_variants/prompt_b/_data/corpus/extracts.parquet")


def test_clearing_removes_old_units_everywhere_and_only_when_applied(tmp_path, monkeypatch, capsys):
    import clear_superseded_units as cli

    study, root = tmp_path / "study", tmp_path / "root"
    _write_study(study)
    (root / "_data/corpus").mkdir(parents=True)
    names = ("keep", "replaced", "2006_b")
    (root / "_data/corpus/sources.yml").write_text(
        yaml.safe_dump([{"Name": n, "filename": f"{n}.pdf", "kind": "pdf"} for n in names])
    )
    (root / "files/pdfs").mkdir(parents=True)
    for n in names:
        (root / f"files/pdfs/{n}.pdf").write_bytes(b"%PDF")
    current = {"keep.pdf::c0000": "same", "replaced.pdf::c0000": "new text", "2006_b.pdf::c0000": "b"}
    monkeypatch.setattr(cli, "ROOT", root)
    monkeypatch.setattr(cli, "current_units", lambda *a: current)
    monkeypatch.setattr("segment_all_documents.load_parameters", lambda r: {"root": "files"})
    args = ["--study", str(study), "--rename", "2016_b=2006_b"]

    before = {p: p.read_bytes() for p in study.rglob("*") if p.is_file()}
    assert cli.main(args) == 0
    assert {p: p.read_bytes() for p in study.rglob("*") if p.is_file()} == before
    assert "Nothing changed" in capsys.readouterr().out

    assert cli.main([*args, "--apply"]) == 0
    expected = ["keep.pdf::c0000", "2006_b.pdf::c0000"]
    for r in (study, study / "_variants/prompt_b"):
        for rel in cli.UNIT_STORES:
            assert pd.read_parquet(r / rel)["unit_id"].tolist() == expected, rel
        phrases = pd.read_parquet(r / "_data/corpus/phrases.parquet")
        assert phrases["Name"].tolist() == ["keep", "2006_b"]
        assert phrases["phrase_id"].tolist() == [f"{u}::0" for u in expected]
        assert list(phrases["embedding"][0]) == [0.0, 1.0]
        inner = pd.read_parquet(r / "_data/corpus/extracts.parquet")["concern_phrases"]
        assert inner[0] is None
        assert list(inner[1]) == [
            {"phrase_id": "2006_b.pdf::c0000:0", "doc_id": "2006_b.pdf", "phrase": "the 2016_b report"}
        ]
    link = study / "_variants/prompt_b_k60/_data/corpus/extracts.parquet"
    assert link.is_symlink() and pd.read_parquet(link)["unit_id"].tolist() == expected
    # Changed and renamed reports are segmented again, so only `keep` stays.
    assert [c["Name"] for c in yaml.safe_load((study / "_data/corpus/chunks.yml").read_text())] == ["keep"]
    with gzip.open(study / "_data/01_chunk/_chunk_cache.yml.gz", "rt") as f:
        assert [c["Name"] for c in yaml.safe_load(f)] == ["keep"]
    backup = next((study / "_data/corpus").glob("extracts.parquet.before-clear-*"))
    assert backup.read_bytes() == before[study / "_data/corpus/extracts.parquet"]

    # With the reports segmented again, which leaves no Name, a second run finds nothing to rewrite.
    (study / "_data/corpus/chunks.yml").write_text(
        yaml.safe_dump([{"unit_id": u, "text": current[u]} for u in expected])
    )
    monkeypatch.setattr(cli, "current_units", lambda *a: {u: current[u] for u in expected})
    before = {p: p.read_bytes() for p in study.rglob("*") if p.is_file()}
    assert cli.main([*args, "--apply"]) == 0
    assert {p: p.read_bytes() for p in study.rglob("*") if p.is_file()} == before


# --- embedded phrases tied to the extract -----------------------------------


def _phrase(text: str, unit: str = "u", **extra) -> dict:
    return {"phrase_id": f"{unit}:{text}", "phrase": text, "kind": "concern", **extra}


def test_current_phrases_drop_superseded_ones_and_keep_vectors():
    cached = [_phrase("a", "old", embedding=[1.0, 0.0]), _phrase("b", "old", embedding=[0.0, 1.0])]
    # Nothing extracted now, so nothing is left.
    assert select_current_phrases([], cached) == []
    assert select_current_phrases(None, cached) == []
    # "b" has gone; "a" keeps its vector and takes the extract's identifier; "c" waits for Embed.
    now = [_phrase("a", "new"), _phrase("c", "new")]
    kept = select_current_phrases(now, cached)
    assert kept == [_phrase("a", "new", embedding=[1.0, 0.0])]
    assert check_embed_out_of_date(now, kept) is True
    assert check_embed_out_of_date(now[:1], kept) is False
    assert select_current_phrases(now, None) == []


def test_only_current_phrases_reach_the_output(tmp_path, monkeypatch):
    from referia.assess.runner import run_populate_all_rows
    from referia.assess.stage_checks import evaluate_check, parse_checks

    ws = _stage_workspace(tmp_path)
    monkeypatch.chdir(ws)
    corpus, cache = ws / "_data/corpus", ws / "_data/02_embed/_embed_cache.parquet"
    cache.parent.mkdir(parents=True, exist_ok=True)
    doc = WEB_REPORT + ".md"
    units = [f"{doc}::c{i:04d}" for i in range(3)]
    texts = [["kept"], [], ["new"]]
    (corpus / "chunks.yml").write_text(
        yaml.safe_dump([{"unit_id": u, "doc_id": doc, "technology": "AI", "year": 2024, "text": "t"} for u in units])
    )
    pd.DataFrame(
        {
            "unit_id": units,
            "concern_payload": ["p"] * 3,
            "concern_phrases": [[_phrase(t, u) for t in ts] for u, ts in zip(units, texts)],
            "benefit_payload": ["p"] * 3,
            "benefit_phrases": [[]] * 3,
            "n_concerns": [len(t) for t in texts],
            "has_concerns": [bool(t) for t in texts],
            "n_benefits": 0,
            "has_benefits": False,
        }
    ).to_parquet(corpus / "extracts.parquet", index=False)
    # Unit 0 is unchanged, unit 1 has lost its phrases, unit 2 has a different one.
    cached = ["kept", "superseded", "replaced"]
    pd.DataFrame(
        {
            "unit_id": units,
            "embedded_phrases": [[_phrase(t, u, embedding=[1.0, 0.0])] for u, t in zip(units, cached)],
            "refresh_embed": False,
        }
    ).to_parquet(cache, index=False)

    def stored() -> list[str]:
        return sorted(pd.read_parquet(corpus / "phrases.parquet")["phrase"])

    check = next(c for c in parse_checks(_frontmatter("02_embed")["checks"]) if "still to embed" in c.name)
    rev = _open_reviewer(ws, "02_embed")
    rev.save_flows()
    assert stored() == ["kept"]
    assert check.on_fail == "stop" and evaluate_check(check, ws)["value"] == 1

    sent = []

    def fake_embed(texts, **kwargs):
        sent.extend(texts)
        return [[0.0, 1.0] for _ in texts]

    monkeypatch.setattr("vongole.functions.phrases.llm_embed", fake_embed)
    rev = _open_reviewer(ws, "02_embed")
    for spec in rev.resolve_execute_specs():
        assert not run_populate_all_rows(rev, spec["field"], spec).failures
    rev.save_flows()
    assert set(sent) == {"kept", "new"}  # Embed looks up the whole corpus at once.
    assert stored() == ["kept", "new"]
    assert evaluate_check(check, ws)["passed"]
