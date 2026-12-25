"""End-to-end Data-Oriented Architecture (DOA) invariants across all stages."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from referia.assess.web_review import WebReviewer
from referia.config.interface import Interface

ROOT = Path(__file__).resolve().parents[1]

STAGES = [
    "00_fetch",
    "01_chunk",
    "02_extract",
    "02_embed",
    "03_cluster",
    "04_grain",
    "05_shared",
    "06_distance",
    "07_fingerprint",
    "08_temporal",
    "09_prompt_sensitivity",
    "10_arms",
    "10_multiverse",
    "11_corpus_sensitivity",
]

EXPECTED_INHERIT = {
    "00_fetch": None,
    "01_chunk": "00_fetch.md",
    "02_extract": "01_chunk.md",
    "02_embed": "02_extract.md",
    "03_cluster": "02_embed.md",
    "04_grain": "03_cluster.md",
    "05_shared": "04_grain.md",
    "06_distance": "05_shared.md",
    "07_fingerprint": "06_distance.md",
    "08_temporal": "07_fingerprint.md",
    "09_prompt_sensitivity": "08_temporal.md",
    "10_arms": "08_temporal.md",
    "10_multiverse": None,  # primary-only gather (CIP-0003 Stage 2): reads stores, inherits none
    "11_corpus_sensitivity": "08_temporal.md",
}

EXPECTED_ALONG = {
    "02_extract": "output",
    "03_cluster": "output",
    "04_grain": "output",
}


def _frontmatter(stage: str) -> dict[str, Any]:
    text = (ROOT / f"{stage}.md").read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---", text, re.S)
    assert match is not None, stage
    return yaml.safe_load(match.group(1))


def _store_paths(block: Any) -> list[str]:
    if block is None:
        return []
    if isinstance(block, list):
        out: list[str] = []
        for item in block:
            out.extend(_store_paths(item))
        return out
    if isinstance(block, dict):
        if "specifications" in block:
            return _store_paths(block["specifications"])
        if "filename" in block:
            directory = str(block.get("directory") or ".").rstrip("/")
            return [f"{directory}/{block['filename']}"]
    return []


def _walk_compute_specs(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if "function" in node and (
            "field" in node or "args" in node or "row_args" in node or "column_args" in node
        ):
            found.append(node)
        for v in node.values():
            found.extend(_walk_compute_specs(v))
    elif isinstance(node, list):
        for item in node:
            found.extend(_walk_compute_specs(item))
    return found


def test_every_stage_declares_proper_inheritance_and_no_manual_data_hstack():
    for stage in STAGES:
        fm = _frontmatter(stage)
        assert "data" not in fm, f"{stage} still declares a manual data: hstack block"
        assert "pack" not in fm, f"{stage} still declares a legacy pack: block"
        inherit = fm.get("inherit")
        expected = EXPECTED_INHERIT[stage]
        if expected is None:
            assert inherit is None, f"{stage} is the DAG root and must not inherit"
            assert fm.get("input", {}).get("mapping") == {}, (
                f"{stage} root input must declare mapping: {{}} to avoid auto-mapping collisions"
            )
        else:
            assert isinstance(inherit, dict) and inherit.get("filename") == expected, (
                f"{stage} expected inherit: {expected}, got {inherit!r}"
            )
            assert inherit.get("along") == EXPECTED_ALONG.get(stage), (
                f"{stage} expected inherit.along={EXPECTED_ALONG.get(stage)!r}, got {inherit!r}"
            )


def test_every_stage_never_reads_and_writes_the_same_store():
    seen_outputs: set[str] = set()
    read_roles = (
        "input",
        "data",
        "constants",
        "parameters",
        "chunks",
        "roster",
        "grounds",
        "phrases",
        "turns",
        "codebook",
        "grain",
        "documents",
    )
    write_roles = ("output", "series", "writedata", "writeseries", "cache", "series_cache")
    for stage in STAGES:
        iface = Interface.from_file(user_file=f"{stage}.md", directory=str(ROOT))
        inputs: set[str] = set()
        for role in read_roles:
            inputs |= set(_store_paths(iface.get(role)))

        outputs: set[str] = set()
        for role in write_roles:
            outputs |= set(_store_paths(iface.get(role)))

        assert outputs, f"{stage} has no declared output/cache destination"
        assert inputs.isdisjoint(outputs), (
            f"{stage} reads and writes the same file: {inputs & outputs}"
        )
        # Every stage owns distinct writable stores (no two stages write the same file).
        raw_fm = _frontmatter(stage)
        own_writes: set[str] = set()
        for role in write_roles:
            own_writes |= set(_store_paths(raw_fm.get(role)))
        assert own_writes.isdisjoint(seen_outputs), (
            f"{stage} writes a store already owned by an earlier stage: {own_writes & seen_outputs}"
        )
        seen_outputs |= own_writes


def test_no_compute_block_passes_hardcoded_file_path_args():
    forbidden = {"metadata_path", "chunks_path", "parameters_path", "output_path"}
    for stage in STAGES:
        fm = _frontmatter(stage)
        for spec in _walk_compute_specs(fm.get("review") or []):
            args = spec.get("args") or {}
            bad = set(args) & forbidden
            assert not bad, f"{stage} passes file path args {bad} to {spec.get('function')}"


def test_constants_and_stage_parameters_are_disjoint_across_inheritance():
    constants = yaml.safe_load((ROOT / "_data/corpus/constants.yml").read_text())[0]
    const_keys = set(constants) - {"index"}

    param_keys_by_stage: dict[str, set[str]] = {}
    for stage in STAGES:
        rows = yaml.safe_load((ROOT / "_data" / stage / "parameters.yml").read_text())
        keys = set(rows[0]) - {"index"}
        assert keys.isdisjoint(const_keys), (
            f"{stage}/parameters.yml duplicates constants.yml keys: {keys & const_keys}"
        )
        param_keys_by_stage[stage] = keys

    for stage in STAGES:
        cur = EXPECTED_INHERIT[stage]
        own = param_keys_by_stage[stage]
        while cur is not None:
            anc = cur.removesuffix(".md")
            overlap = own & param_keys_by_stage[anc]
            assert not overlap, (
                f"{stage}/parameters.yml collides with inherited {anc}/parameters.yml: {overlap}"
            )
            cur = EXPECTED_INHERIT[anc]


def _stage_workspace(tmp_path: Path) -> Path:
    """Copy tracked stage configs + seed minimal synthetic upstream stores in tmp_path."""
    for stage in STAGES:
        shutil.copy2(ROOT / f"{stage}.md", tmp_path / f"{stage}.md")
        dst_dir = tmp_path / "_data" / stage
        dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "_data" / stage / "parameters.yml", dst_dir / "parameters.yml")
    shutil.copy2(ROOT / "_data" / "10_multiverse" / "findings.yml", tmp_path / "_data" / "10_multiverse" / "findings.yml")

    corpus_dir = tmp_path / "_data" / "corpus"
    corpus_dir.mkdir(parents=True, exist_ok=True)
    for name in ("constants.yml", "sources.yml", "corpus_metadata.yml", "pipeline.yml"):
        shutil.copy2(ROOT / "_data" / "corpus" / name, corpus_dir / name)

    (tmp_path / "_compute").symlink_to(ROOT / "_compute", target_is_directory=True)
    (tmp_path / "analysis").symlink_to(ROOT / "analysis", target_is_directory=True)
    (tmp_path / "files" / "pdfs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "files" / "html").mkdir(parents=True, exist_ok=True)

    # Seed minimal synthetic grain boundary stores (chunks.yml and phrases.parquet)
    # for two real corpus documents so any stage can be opened standalone in tests.
    sources = yaml.safe_load((corpus_dir / "sources.yml").read_text())[:2]
    meta_by_name = {
        m["Name"]: m for m in yaml.safe_load((corpus_dir / "corpus_metadata.yml").read_text())
    }
    chunks = []
    for src in sources:
        m = meta_by_name[src["Name"]]
        chunks.append(
            {
                "unit_id": f"{src['Name']}.pdf::c0000",
                "Name": src["Name"],
                "filename": src["filename"],
                "segment_strategy": "pub_dialogue.v1",
                "aspect": "body_chunks",
                "year": m["year"],
                "technology": m["technology"],
                "technology_data_split": m["technology_data_split"],
                "doc_id": m["doc_id"],
                "chunk_index": 0,
                "page_start": 1,
                "page_end": 1,
                "word_count": 45,
                "text": "Participants discussed safety and public benefit.",
            }
        )
    (corpus_dir / "chunks.yml").write_text(yaml.safe_dump(chunks, sort_keys=False), encoding="utf-8")

    phrases_df = pd.DataFrame(
        [
            {
                "phrase_id": "p0",
                "phrase": "risk one",
                "kind": "concern",
                "embedding": [1.0, 0.0],
                "unit_id": chunks[0]["unit_id"],
                "doc_id": chunks[0]["doc_id"],
                "Name": chunks[0]["Name"],
                "filename": chunks[0]["filename"],
                "technology": chunks[0]["technology"],
                "technology_data_split": chunks[0]["technology_data_split"],
                "year": chunks[0]["year"],
            },
            {
                "phrase_id": "p1",
                "phrase": "gain one",
                "kind": "benefit",
                "embedding": [0.0, 1.0],
                "unit_id": chunks[0]["unit_id"],
                "doc_id": chunks[0]["doc_id"],
                "Name": chunks[0]["Name"],
                "filename": chunks[0]["filename"],
                "technology": chunks[0]["technology"],
                "technology_data_split": chunks[0]["technology_data_split"],
                "year": chunks[0]["year"],
            },
            {
                "phrase_id": "p2",
                "phrase": "risk two",
                "kind": "concern",
                "embedding": [0.8, 0.6],
                "unit_id": chunks[1]["unit_id"],
                "doc_id": chunks[1]["doc_id"],
                "Name": chunks[1]["Name"],
                "filename": chunks[1]["filename"],
                "technology": chunks[1]["technology"],
                "technology_data_split": chunks[1]["technology_data_split"],
                "year": chunks[1]["year"],
            },
            {
                "phrase_id": "p3",
                "phrase": "gain two",
                "kind": "benefit",
                "embedding": [0.6, 0.8],
                "unit_id": chunks[1]["unit_id"],
                "doc_id": chunks[1]["doc_id"],
                "Name": chunks[1]["Name"],
                "filename": chunks[1]["filename"],
                "technology": chunks[1]["technology"],
                "technology_data_split": chunks[1]["technology_data_split"],
                "year": chunks[1]["year"],
            },
        ]
    )
    phrases_df.to_parquet(corpus_dir / "phrases.parquet", index=False)
    return tmp_path


def _lynguine_reads_multiverse_stores() -> bool:
    """True once lynguine has `parquet_directory` (CIP-0037) and `payload_field` (CIP-0036)."""
    import inspect

    from lynguine.access import io, io_types

    return "parquet_directory" in getattr(io_types, "RESERVED_IO_TYPES", ()) and (
        "payload_field" in inspect.signature(io.read_files).parameters
    )


def _open_reviewer(ws: Path, stage: str) -> WebReviewer:
    return WebReviewer(
        user_file=f"{stage}.md",
        directory=str(ws),
        compute_profile="development",
        candidate_paths=[str(ROOT / "_compute")],
        project_root=str(ROOT),
    )


def test_every_stage_loads_saves_and_inherits_across_full_pipeline(tmp_path, monkeypatch):
    ws = _stage_workspace(tmp_path)
    monkeypatch.chdir(ws)

    # Start from clean upstream inputs ONLY (remove synthetic grain-boundary seeds so
    # 01_chunk -> 02_extract -> 02_embed -> 03_cluster -> 04_grain..11_corpus_sensitivity
    # prove every saved output file is genuinely loaded by downstream stages).
    (ws / "_data" / "corpus" / "chunks.yml").unlink()
    (ws / "_data" / "corpus" / "phrases.parquet").unlink()

    for stage in STAGES:
        if stage == "10_multiverse" and not _lynguine_reads_multiverse_stores():
            # The gather reads list-valued YAML (CIP-0036) and projected Parquet (CIP-0037)
            # across branches; its page cannot load until lynguine ships both readers.
            continue
        rev = _open_reviewer(ws, stage)
        cdf = rev._data

        if stage == "00_fetch":
            assert len(cdf.index) == 71
            rev.save_flows()
            assert (ws / "_data" / "corpus" / "corpus_metadata.yml").exists()

        elif stage == "01_chunk":
            assert len(cdf.index) == 71
            rev.set_index("2024_DSITCDEI_TrackerWave4")
            assert cdf.get_value_column("segment_path") == "html/2024_DSITCDEI_TrackerWave4.md"
            assert cdf.get_value_column("segment_reader") == "markdown"
            assert cdf.get_value_column("doc_id") == "2024_DSITCDEI_TrackerWave4.pdf"
            cdf.set_value_column(
                [
                    {
                        "unit_id": "2024_DSITCDEI_TrackerWave4.pdf::c0000",
                        "text": "Public dialogue participants discussed AI safety and accountability.",
                        "chunk_index": 0,
                        "word_count": 9,
                        "segment_strategy": "pub_dialogue.v1",
                        "aspect": "body_chunks",
                    }
                ],
                "units",
            )
            rev.set_index("2016_EA_Nanotechnology_and_Environment")
            assert int(cdf.get_value_column("year")) == 2006
            assert cdf.get_value_column("segment_path") == "pdfs/2016_EA_Nanotechnology_and_Environment.pdf"
            assert cdf.get_value_column("segment_reader") == "pdf"
            cdf.set_value_column(
                [
                    {
                        "unit_id": "2016_EA_Nanotechnology_and_Environment.pdf::c0000",
                        "text": "Participants weighed environmental precaution and public benefit.",
                        "chunk_index": 0,
                        "word_count": 7,
                        "segment_strategy": "pub_dialogue.v1",
                        "aspect": "body_chunks",
                    }
                ],
                "units",
            )
            rev.save_flows()
            assert (ws / "_data" / "corpus" / "chunks.yml").exists()

        elif stage == "02_extract":
            # Inherited along output from 01_chunk.md (chunks.yml + constants)!
            assert len(cdf.index) == 2
            assert cdf.get_value_column("extract_sentinel_concern") == "NO_CONCERN"
            for idx, uid in enumerate(list(cdf.index)):
                rev.set_index(uid)
                cdf.set_value_column(
                    [{"phrase_id": f"c{idx}", "phrase": f"concern phrase {idx}", "kind": "concern"}],
                    "concern_phrases",
                )
                cdf.set_value_column(
                    [{"phrase_id": f"b{idx}", "phrase": f"benefit phrase {idx}", "kind": "benefit"}],
                    "benefit_phrases",
                )
            rev.save_flows()
            assert (ws / "_data" / "corpus" / "extracts.parquet").exists()

        elif stage == "02_embed":
            # Inherited 02_extract.md (chunks.yml + extracts.parquet)!
            assert len(cdf.index) == 2
            vecs = [[1.0, 0.0], [0.0, 1.0], [0.8, 0.6], [0.6, 0.8]]
            vi = 0
            for uid in list(cdf.index):
                rev.set_index(uid)
                merged = list(cdf.get_value_column("extraction_phrases") or [])
                assert len(merged) == 2, f"merge_phrase_lists did not populate {uid}"
                assert bool(cdf.get_value_column("refresh_embed")) is True
                with_vecs = []
                for item in merged:
                    d = dict(item)
                    d["embedding"] = vecs[vi % len(vecs)]
                    vi += 1
                    with_vecs.append(d)
                cdf.set_value_column(with_vecs, "embedded_phrases")
                cdf.set_value_column(False, "refresh_embed")
            rev.save_flows()
            cache_path = ws / "_data" / "02_embed" / "_embed_cache.parquet"
            assert cache_path.exists()
            cache_df = pd.read_parquet(cache_path)
            assert "embedded_phrases" in cache_df.columns
            assert "extraction_phrases" not in cache_df.columns
            assert (ws / "_data" / "corpus" / "phrases.parquet").exists()
            assert not (ws / "_data" / "corpus" / "records.parquet").exists()

        elif stage == "03_cluster":
            # Singleton-output reduction stage: tall phrases.parquet input (4 rows)
            # reduced via column_args into singleton codebook.parquet (select: corpus).
            assert len(cdf.index) == 4
            assert isinstance(cdf._d["output"], pd.Series)
            assert cdf._d["output"].name == "corpus"
            fm_03 = _frontmatter("03_cluster")
            fit_entry = next(
                e for e in fm_03["review"] if e.get("field") == "fit_kmeans_by_kind"
            )
            rev.run_populate({"compute": fit_entry["args"]["compute"]})
            rev.save_flows()
            assert (ws / "_data" / "corpus" / "codebook.parquet").exists()

        elif stage == "10_multiverse":
            # Primary-only gather (CIP-0003 Stage 2): the input rows are the branches
            # (here only the primary run, named "."), reduced into a singleton output.
            assert list(cdf.index) == ["."]
            assert isinstance(cdf._d["output"], pd.Series)
            assert cdf._d["output"].name == "corpus"
            fm_10 = _frontmatter("10_multiverse")
            gather_entry = next(
                e for e in fm_10["review"] if e.get("field") == "gather_multiverse"
            )
            rev.run_populate({"compute": gather_entry["args"]["compute"]})
            # Only the primary branch exists here, so the gather must say it is incomplete.
            assert cdf.get_value_column("multiverse_complete") is False
            assert cdf.get_value_column("multiverse_problems")
            rev.save_flows()
            assert (ws / "_data" / "corpus" / "multiverse.yml").exists()

        else:
            # All corpus-grain stages 04_grain .. 11_corpus_sensitivity inherit along output
            # from codebook.parquet and save cleanly at index ["corpus"].
            assert list(cdf.index) == ["corpus"], stage
            if stage == "04_grain":
                assert len(cdf.get_value_column("cluster_ids")) == 4
                assert set(cdf.get_value_column("doc_ids")) == {
                    "2024_DSITCDEI_TrackerWave4.pdf",
                    "2016_EA_Nanotechnology_and_Environment.pdf",
                }
            if stage == "10_arms":
                # Arms read upstream parameters through inheritance.
                assert cdf.get_value_column("n_lens_runs") is not None
                assert cdf.get_value_column("sigma2_rules")
                assert cdf.get_value_column("arm_baselines") == "technology_weighted,pooled"
            if stage == "11_corpus_sensitivity":
                assert list(cdf.get_value_column("technologies_data_split")) == [
                    "Nanotechnology",
                    "Nanotechnology",
                    "AI",
                    "AI",
                ]
            chunks_before = (ws / "_data" / "corpus" / "chunks.yml").read_bytes()
            meta_before = (ws / "_data" / "corpus" / "corpus_metadata.yml").read_bytes()
            rev.save_flows()
            # Downstream corpus-grain saves must NEVER mutate upstream chunks.yml or corpus_metadata.yml!
            assert (ws / "_data" / "corpus" / "chunks.yml").read_bytes() == chunks_before
            assert (ws / "_data" / "corpus" / "corpus_metadata.yml").read_bytes() == meta_before


def test_fetch_to_chunk_round_trip_preserves_inputs_and_propagates_inherited_edits(
    tmp_path, monkeypatch
):
    ws = _stage_workspace(tmp_path)
    monkeypatch.chdir(ws)

    sources_path = ws / "_data" / "corpus" / "sources.yml"
    sources_before = sources_path.read_text(encoding="utf-8")

    # 1. Mutate an output field in 00_fetch and save via save_flows.
    rev_00 = _open_reviewer(ws, "00_fetch")
    cdf_00 = rev_00._data
    rev_00.set_index("2004_RoyalSociety_Nanotechnology")
    cdf_00.set_value_column("AI", "technology_data_split")
    cdf_00.set_value_column("ok", "status")
    rev_00.save_flows()

    # Static input store (sources.yml) is untouched; output store holds only output fields.
    assert sources_path.read_text(encoding="utf-8") == sources_before
    saved_meta = {
        r["Name"]: r
        for r in yaml.safe_load((ws / "_data" / "corpus" / "corpus_metadata.yml").read_text())
    }
    row_meta = saved_meta["2004_RoyalSociety_Nanotechnology"]
    assert row_meta["technology_data_split"] == "AI"
    assert row_meta["status"] == "ok"
    assert "source_url" not in row_meta
    assert "filename" not in row_meta
    assert "kind" not in row_meta

    # 2. Load 01_chunk (which inherits 00_fetch.md) — edited metadata flows in automatically.
    rev_01 = _open_reviewer(ws, "01_chunk")
    cdf_01 = rev_01._data
    rev_01.set_index("2004_RoyalSociety_Nanotechnology")
    assert cdf_01.get_value_column("technology_data_split") == "AI"
    assert cdf_01.get_value_column("doc_id") == "2004_RoyalSociety_Nanotechnology.pdf"
    cdf_01.set_value_column(
        [
            {
                "unit_id": "2004_RoyalSociety_Nanotechnology.pdf::c0000",
                "text": "hello",
                "chunk_index": 0,
                "word_count": 1,
            }
        ],
        "units",
    )
    rev_01.save_flows()

    exploded = yaml.safe_load((ws / "_data" / "corpus" / "chunks.yml").read_text())
    assert len(exploded) == 1
    assert exploded[0]["unit_id"] == "2004_RoyalSociety_Nanotechnology.pdf::c0000"
    assert exploded[0]["doc_id"] == "2004_RoyalSociety_Nanotechnology.pdf"
    assert exploded[0]["technology_data_split"] == "AI"


def test_embed_stage_computes_have_disjoint_inputs_and_outputs():
    fm = _frontmatter("02_embed")
    specs = _walk_compute_specs(fm)
    assert specs, "02_embed must declare compute specifications"
    for spec in specs:
        field = spec.get("field")
        if not field:
            continue
        read_cols = set((spec.get("row_args") or {}).values()) | set(
            (spec.get("column_args") or {}).values()
        )
        assert field not in read_cols, (
            f"02_embed function {spec.get('function')!r} both reads and writes {field!r}"
        )


def test_every_multiverse_eligible_parameter_is_read_by_a_stage_compute():
    import _compute
    from vongole.registry import get_registry
    from vongole.seeds import load_seeds

    load_seeds()
    reg = get_registry()
    local_by_name = {
        getattr(_compute, attr).__candidate__["name"]: getattr(_compute, attr).__candidate__["spec"]
        for attr in dir(_compute)
        if hasattr(getattr(_compute, attr), "__candidate__")
    }

    manifest = yaml.safe_load((ROOT / "_data" / "corpus" / "pipeline.yml").read_text(encoding="utf-8"))
    eligible_count = 0
    for node in manifest.get("nodes") or []:
        stage_id = node["id"]
        params_path = ROOT / (node.get("parameters_path") or f"_data/{stage_id}/parameters.yml")
        params_raw = yaml.safe_load(params_path.read_text(encoding="utf-8")) or {}
        if isinstance(params_raw, list):
            param_keys: set[str] = set()
            for item in params_raw:
                if isinstance(item, dict):
                    param_keys.update(item.keys())
        elif isinstance(params_raw, dict):
            param_keys = set(params_raw.keys())
        else:
            param_keys = set()

        fm = _frontmatter(stage_id)
        specs = _walk_compute_specs(fm)

        for knob in node.get("parameters") or []:
            if not isinstance(knob, dict) or not knob.get("multiverse_eligible"):
                continue
            eligible_count += 1
            key = knob["key"]
            assert key in param_keys, (
                f"Multiverse-eligible parameter {stage_id}.{key} missing from {params_path}"
            )
            readers: list[str] = []
            for spec in specs:
                fn_name = spec["function"]
                arg_map = {**(spec.get("row_args") or {}), **(spec.get("column_args") or {})}
                matching_kw = [kw for kw, col in arg_map.items() if col == key]
                if not matching_kw:
                    continue
                cand_spec = local_by_name.get(fn_name) or (
                    reg[fn_name].spec if fn_name in reg else None
                )
                assert cand_spec is not None, f"Unresolved compute function {fn_name!r} on {stage_id}"
                for kw in matching_kw:
                    assert kw in cand_spec.inputs, (
                        f"{stage_id} passes {key!r} as {kw!r} to {fn_name!r}, "
                        f"which only accepts {sorted(cand_spec.inputs)}"
                    )
                    readers.append(fn_name)
            assert readers, (
                f"Multiverse-eligible parameter {stage_id}.{key} is never wired into any "
                f"compute specification on {stage_id}.md"
            )
    assert eligible_count >= 6

