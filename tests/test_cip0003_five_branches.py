"""CIP-0003 Stage 2 end to end: five synthetic branches, run and gathered by referia.

The stages, variant folders, stores and gather page are the study's own. Only
the corpus (random phrases around a few topics) and the LLM replies are made up,
so the values of the findings mean nothing here.

Needs a referia whose link-mode variants can save every stage they own
(referia backlog 2026-12-25_cip002f-owned-parameters-linked).
"""

from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd
import pytest
import yaml
from referia.assess.pipeline_run import execute_run, plan_run
from referia.assess.variants import prepare_variants, variant_statuses
from referia.assess.web_review import WebReviewer

from tests.test_dataflow_architecture import ROOT, _stage_workspace

N_TOPICS = 12
DIM = 16
VARIANT_K = {"v1": 9, "v2": 10, "v3": 13, "v4": 14}
HEADLINE_CLUSTERS = [
    "Data Privacy and Transparency Concerns",
    "Data Privacy Concerns",
    "Concerns about Automated Decision-Making",
]


def _fake_llm():
    """Replies for the cluster-label and lens prompts, read off the topic number in each phrase."""
    rng = np.random.default_rng(0)
    given: set[str] = set()

    def reply(prompt, **_kwargs):
        if "Give a short label" in prompt:
            exemplar = re.search(r"^- (.*)$", prompt, re.M).group(1)
            topic = int(re.search(r"topic(\d+)", exemplar).group(1))
            is_concern = "phrases are concerns" in prompt
            label = HEADLINE_CLUSTERS[topic] if is_concern and topic < 3 else f"Theme {topic}"
            if label in given:  # two clusters on one topic; a name is used once
                label = f"{label} ({len(given)})"
            given.add(label)
            return json.dumps({"label": label, "description": exemplar})
        topics = [int(t) for t in re.findall(r"^\d+: .*?topic(\d+)", prompt, re.M)]
        if "exactly these" in prompt:
            names = re.findall(r"^- (.*)$", prompt.split("verbatim:")[1], re.M)
            lens_of = np.arange(N_TOPICS) % len(names)
        else:
            names = [f"Free lens {j}" for j in range(4)]
            lens_of = rng.permutation(N_TOPICS) % len(names)
        return json.dumps({
            "framing_lenses": [
                {"name": name, "description": "",
                 "cluster_ids": [i for i, t in enumerate(topics) if lens_of[t] == j]}
                for j, name in enumerate(names)
            ]
        })

    return reply


def _write_corpus(ws):
    corpus = ws / "_data" / "corpus"
    by_tech: dict[str, list[dict]] = {}
    for m in yaml.safe_load((corpus / "corpus_metadata.yml").read_text()):
        by_tech.setdefault(m["technology"], []).append(m)
    docs = by_tech["AI"][:8] + [m for t, ms in by_tech.items() if t != "AI" for m in ms[:2]]

    rng = np.random.default_rng(1)
    centres = {kind: rng.normal(size=(N_TOPICS, DIM)) for kind in ("concern", "benefit")}
    chunks, extracts, phrases = [], [], []
    for d in docs:
        shared = {
            "unit_id": f"{d['doc_id']}::c0000", "doc_id": d["doc_id"], "Name": d["Name"],
            "filename": d["doc_id"], "technology": d["technology"],
            "technology_data_split": d["technology_data_split"], "year": d["year"],
        }
        chunks.append({**shared, "text": "text", "chunk_index": 0, "word_count": 1})
        extracts.append({
            "unit_id": shared["unit_id"], "n_concerns": 1, "has_concerns": True,
            "n_benefits": 1, "has_benefits": True,
        })
        for kind, centre in centres.items():
            for i in range(N_TOPICS):
                topic = int(rng.integers(N_TOPICS)) if i % 2 else i
                vec = centre[topic] + 0.2 * rng.normal(size=DIM)
                phrases.append({
                    **shared, "phrase_id": f"{shared['unit_id']}-{kind}-{i}",
                    "phrase": f"topic{topic} phrase {i}", "kind": kind,
                    "embedding": (vec / np.linalg.norm(vec)).tolist(),
                })
    (corpus / "chunks.yml").write_text(yaml.safe_dump(chunks), encoding="utf-8")
    pd.DataFrame(extracts).to_parquet(corpus / "extracts.parquet", index=False)
    pd.DataFrame(phrases).to_parquet(corpus / "phrases.parquet", index=False)


def _set_parameters(ws, stage, **values):
    path = ws / "_data" / stage / "parameters.yml"
    records = yaml.safe_load(path.read_text())
    records[0].update(values)
    path.write_text(yaml.safe_dump(records), encoding="utf-8")


def _set_five_branch_checks(ws):
    """Keep this synthetic study on five branches after the live page moves with the grid."""
    path = ws / "10_multiverse.md"
    text = path.read_text()
    for column, expect in (
        ("n_branches", 5),
        ("n_fingerprint_results", 400),
        ("n_cross_cutting_results", 30),
        ("n_distance_results", 10),
        ("n_temporal_results", 10),
    ):
        text, n = re.subn(
            rf"(column: {column}\n    expect: )\d+",
            rf"\g<1>{expect}",
            text,
            count=1,
        )
        if n != 1:
            raise AssertionError(f"could not set {column} check")
    path.write_text(text)


def _open(root, ws, page):
    """Open a page with the study's candidates loaded from the repository."""
    return WebReviewer(
        page, str(root), allowed_roots=[str(root), str(ws)],
        compute_profile="development", candidate_paths=[str(ROOT / "_compute")],
        project_root=str(ROOT),
    )


def _page_text(ws):
    """The text of the gather page's viewers, as it is served."""
    page = _open(ws, ws, "10_multiverse.md")
    return re.sub(r"<[^>]+>", " ", "".join(page.render_viewer_html(v) for v in page.get_viewer_specs()))


def _run(root, ws, **selection):
    """`referia run` over the study's pages."""

    def opener(path):
        return _open(root, ws, path.rsplit("/", 1)[-1])

    plan = plan_run(root, count_rows=False, opener=opener, **selection)
    # The write-up's cluster and phrase counts do not apply to a synthetic corpus.
    accept = {
        name: "synthetic corpus" for name in plan.check_names
        & {"clustered phrases", "concern clusters", "benefit clusters"}
    }
    return execute_run(plan, snapshot=False, opener=opener, accept=accept)


@pytest.fixture(scope="module")
def branches(tmp_path_factory):
    """A study run to 10_arms in the primary and in four variants."""
    import vongole.functions.llm as llm
    from vongole.seeds import load_seeds

    ws = _stage_workspace(tmp_path_factory.mktemp("five"))
    _write_corpus(ws)
    _set_parameters(ws, "03_cluster", n_vq=N_TOPICS, kmeans_n_init=2)
    _set_parameters(ws, "04_grain", sigma2_steps=5)
    _set_parameters(ws, "05_shared", n_permutations=100)
    _set_parameters(ws, "06_distance", permanova_permutations=99)
    _set_parameters(ws, "08_temporal", temporal_permanova_permutations=99)
    (ws / "_data" / "10_multiverse" / "variants.yml").write_text(yaml.safe_dump(
        [{"name": n, "set": {"03_cluster": {"n_vq": k}}} for n, k in VARIANT_K.items()],
        sort_keys=False,
    ))
    _set_five_branch_checks(ws)

    with pytest.MonkeyPatch.context() as patch:
        load_seeds()  # register the real function before replacing it
        patch.setattr(llm, "llm_complete", _fake_llm())
        assert _run(ws, ws, from_stage="03_cluster", to="10_arms").state == "completed"
        for folder in prepare_variants(ws):
            result = _run(folder, ws, to="10_arms")
            assert result.state == "completed", result.error
    return ws


def _gather(ws):
    result = _run(ws, ws, only="10_multiverse")
    record = yaml.safe_load((ws / "_data" / "corpus" / "multiverse.yml").read_text())[0]
    return result, record


def _write_findings(ws, findings):
    (ws / "_data" / "10_multiverse" / "findings.yml").write_text(
        yaml.safe_dump([{"index": "pub-dialogue-v1", "headline_findings": findings}], sort_keys=False)
    )


def _restated(primary):
    """The shipped findings, turned to agree with this primary run.

    Follows backlog 2026-12-25_cip0003-restate-findings: take the value now, and
    turn the rule round where the direction has changed. A finding with no value
    in the synthetic corpus is left out.
    """
    opposite = {"gt": "le", "ge": "lt", "lt": "ge", "le": "gt"}
    holds = {"gt": np.greater, "ge": np.greater_equal, "lt": np.less, "le": np.less_equal}
    shipped = yaml.safe_load((ROOT / "_data/10_multiverse/findings.yml").read_text())[0]
    out = []
    for f, now in zip(shipped["headline_findings"], primary["findings"], strict=True):
        assert f["id"] == now["id"]
        if now["value"] is None:
            continue
        rule = dict(f["holds_if"])
        if not holds[rule["op"]](now["value"], rule["value"]):
            rule["op"] = opposite[rule["op"]]
        out.append({**f, "holds_if": rule, "primary_value": round(now["value"], 4)})
    return out


@pytest.fixture(scope="module")
def unsettled(branches):
    """The first gather: findings from another run, and no cut-off.

    The live study now records restated findings and a chosen cut-off, so the
    workspace copies both. Unset the cut-off here so the unsettled gather still
    withholds a verdict for that reason.
    """
    _set_parameters(branches, "10_multiverse", match_min_cosine=None)
    return (*_gather(branches), _page_text(branches))


@pytest.fixture(scope="module")
def settled(branches, unsettled):
    """The study once the findings are restated and the cut-off is set."""
    findings = _restated(unsettled[1]["multiverse_primary"])
    _write_findings(branches, findings)
    _set_parameters(branches, "10_multiverse", match_min_cosine=0.5)
    return branches, findings


def test_variants_run_to_the_arms_are_current(branches):
    assert {s["name"]: (s["status"], s["changed"]) for s in variant_statuses(branches)} == {
        name: ("current", []) for name in VARIANT_K
    }


def test_no_verdict_until_the_findings_and_the_cut_off_are_settled(unsettled):
    result, record, page = unsettled
    assert result.state == "failed"
    assert record["n_branches"] == 5  # nothing is missing but the decisions
    assert record["multiverse_complete"] is False
    assert not record["multiverse_findings"] and not record["multiverse_matches"]
    problems = record["multiverse_problems"]
    assert problems[0].startswith("match_min_cosine is not set")
    assert len(problems) > 1 and all(p.startswith("finding ") for p in problems[1:])

    primary = record["multiverse_primary"]
    assert len(primary["findings"]) == 25
    assert len(primary["lens_gaps"]["concern"]) == 10 and len(primary["lens_gaps"]["benefit"]) == 11
    assert len(primary["largest_cluster_gaps"]["concern"]) == 10
    for kind in ("concern", "benefit"):
        assert primary["matching"][kind]["matched"]["n"] > 0

    assert "Not a verdict." in page and "Withheld until the gather is complete." in page
    assert "Complete:" not in page
    assert "Choosing the cut-off" in page


def test_five_branches_gather_to_a_complete_multiverse(settled):
    ws, declared = settled
    result, record = _gather(ws)
    assert result.state == "completed", result.error
    assert record["multiverse_complete"] is True, record["multiverse_problems"]
    assert record["n_branches"] == 5
    assert record["n_fingerprint_results"] == 400
    assert record["n_cross_cutting_results"] == 30
    assert record["n_distance_results"] == record["n_temporal_results"] == 10

    findings = {f["id"]: f for f in record["multiverse_findings"]}
    assert list(findings) == [f["id"] for f in declared]
    assert {f["outcome"] for f in declared} == {"fingerprint", "cross_cutting", "distance", "temporal"}
    distinct = {"lens_gap": 200, "cluster_gap": 10}
    by_outcome = {"cross_cutting": 15, "distance": 5, "temporal": 5}
    for f in findings.values():
        expected = distinct.get(f["measure"]) or by_outcome[f["outcome"]]
        assert f["n_configurations"] == expected, f["id"]
        assert f["holds"] + f["reverses"] + f["not_found"] == expected, f["id"]

    page = _page_text(ws)
    assert "Complete: 5 branches" in page
    assert "Not a verdict." not in page and "Withheld" not in page

    # No branch item is matched to two primary items.
    for branch in record["multiverse_matches"]["branches"].values():
        for records in branch["clusters"].values():
            used = [r["match"] for r in records if r["match"] is not None]
            assert len(used) == len(set(used))
        for runs in branch["lenses"].values():
            for lenses in runs.values():
                used = [r["match"] for r in lenses.values() if r["match"] is not None]
                assert len(used) == len(set(used))


def test_running_again_notices_a_branch_that_has_gone(settled):
    branches, _ = settled
    assert _gather(branches)[1]["multiverse_complete"] is True
    arms = branches / "_variants" / "v2" / "_data" / "corpus" / "multiverse_arms.yml"
    saved = arms.read_bytes()
    arms.unlink()
    try:
        result, record = _gather(branches)
        assert result.state == "failed"
        assert record["multiverse_complete"] is False
        # The arms lead the join, so a branch without them has no row at all.
        assert "v2: missing arms, lenses, codebook" in record["multiverse_problems"]
        assert record["multiverse_findings"] in (None, [])
    finally:
        arms.write_bytes(saved)
