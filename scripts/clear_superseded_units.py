#!/usr/bin/env python3
"""Remove units that no longer match the corpus files from the derived stores (CIP-0005).

Segments every report in ``sources.yml`` from its current file and compares the
units with ``_data/corpus/chunks.yml``. Units whose text has changed, and units
of reports that have left the roster, are removed from the chunk, extract,
embedding and phrase stores of the primary run and of each variant that owns
its own copy. Units of a renamed report keep their extracts under the new name.

Without ``--apply`` it only reports. With it, each file is kept beside the new
one as ``<name>.before-clear-<time>``. It makes no LLM or embedding calls, and
rebuilds nothing: the next run from ``01_chunk`` fills the gaps.

Take a ``referia snapshot`` first. Run from the study root::

    .venv/bin/python scripts/clear_superseded_units.py \\
        --rename 2016_EA_Nanotechnology_and_Environment=2006_EA_Nanotechnology_and_Environment
"""

from __future__ import annotations

import argparse
import gzip
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis.unit_update import summary_by_report, units_to_keep  # noqa: E402

Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
Dumper = getattr(yaml, "CSafeDumper", yaml.SafeDumper)

UNIT_STORES = (
    "_data/corpus/extracts.parquet",
    "_data/corpus/phrases.parquet",
    "_data/02_extract/_extract_cache.parquet",
    "_data/02_embed/_embed_cache.parquet",
)
NAME_COLUMNS = ("phrase_id", "chunk_id", "doc_id", "Name", "filename")


def _segment(job: Tuple[Mapping[str, Any], str, Mapping[str, Any]]) -> Dict[str, str]:
    from segment_all_documents import segment_report

    src, files_root, params = job
    return {u["unit_id"]: u["text"] for u in segment_report(src, Path(files_root), params)["units"]}


def current_units(sources: List[Mapping[str, Any]], files_root: Path, params: Mapping[str, Any]) -> Dict[str, str]:
    """``{unit_id: text}`` from the files now in ``files_root``."""
    jobs = [(src, str(files_root), params) for src in sources]
    out: Dict[str, str] = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for units in pool.map(_segment, jobs):
            out.update(units)
    return out


def owned_stores(study: Path) -> List[Path]:
    """Per-unit stores that are real files; a variant's links lead to one of these."""
    roots = [study, *sorted(p for p in (study / "_variants").glob("*") if p.is_dir())]
    return [
        root / rel
        for root in roots
        for rel in UNIT_STORES
        if (root / rel).is_file() and not (root / rel).is_symlink()
    ]


def _replace(path: Path, stamp: str, write) -> None:
    """Write a new file beside ``path``, keep the old one as a backup, then swap."""
    tmp = path.with_name(f"{path.name}.tmp-{stamp}")
    write(tmp)
    os.link(path, path.with_name(f"{path.name}.before-clear-{stamp}"))
    os.replace(tmp, path)


def rename_names(array: pa.Array, renames: Mapping[str, str], name: str = "") -> pa.Array:
    """``array`` with renamed reports in its ``NAME_COLUMNS``, including those inside lists of records.

    Text such as a phrase or a quote is never changed.
    """
    kind = array.type
    if pa.types.is_string(kind) or pa.types.is_large_string(kind):
        if name in NAME_COLUMNS:
            for old, new in renames.items():
                array = pc.replace_substring(array, pattern=old, replacement=new)
        return array
    if pa.types.is_struct(kind) and any(f.name in NAME_COLUMNS for f in kind):
        fields = [rename_names(pc.struct_field(array, f.name), renames, f.name) for f in kind]
        return pa.StructArray.from_arrays(fields, fields=list(kind), mask=array.is_null())
    if (pa.types.is_list(kind) or pa.types.is_large_list(kind)) and pa.types.is_struct(kind.value_type):
        values = rename_names(array.values, renames)
        return type(array).from_arrays(array.offsets, values, type=kind, mask=array.is_null())
    return array


def clear_parquet(path: Path, keep: Mapping[str, str], renames: Mapping[str, str], stamp: str) -> bool:
    """Keep the rows in ``keep``, under their new identifiers. The schema is unchanged.

    Returns False, leaving the file alone, when there is nothing to change.
    """
    stored = table = pq.read_table(path)
    table = table.filter(pc.is_in(table["unit_id"], value_set=pa.array(list(keep), pa.string())))
    ids = [keep[u] for u in table["unit_id"].to_pylist()]
    table = table.set_column(
        table.schema.get_field_index("unit_id"), table.schema.field("unit_id"),
        pa.array(ids, table.schema.field("unit_id").type),
    )
    for i, field in enumerate(table.schema):
        column = pa.chunked_array([rename_names(c, renames, field.name) for c in table[i].chunks], type=field.type)
        table = table.set_column(i, field, column)
    if table.equals(stored):
        return False
    _replace(path, stamp, lambda tmp: pq.write_table(table, tmp))
    return True


def report_name(unit_id: str) -> str:
    """The report a unit belongs to. Not every row in ``chunks.yml`` has a ``Name``."""
    return Path(unit_id.partition("::")[0]).stem


def clear_chunk_stores(study: Path, chunks: List[dict], keep: Mapping[str, str], changed: set, stamp: str) -> None:
    """Drop the chunks and cached units of every report with a change.

    Segmentation is free, so a changed or renamed report is dropped whole and
    segmented again by the next run.
    """
    path = study / "_data/corpus/chunks.yml"
    rows = [r for r in chunks if r["unit_id"] in keep and report_name(r["unit_id"]) not in changed]
    _replace(path, stamp, lambda tmp: tmp.write_text(
        yaml.dump(rows, Dumper=Dumper, sort_keys=False, allow_unicode=True), encoding="utf-8"))
    cache = study / "_data/01_chunk/_chunk_cache.yml.gz"
    if cache.is_file():
        with gzip.open(cache, "rt", encoding="utf-8") as f:
            cached = yaml.load(f, Loader=Loader) or []
        names = {report_name(r["unit_id"]) for r in rows}

        def write(tmp: Path) -> None:
            with gzip.open(tmp, "wt", encoding="utf-8") as f:
                yaml.dump([r for r in cached if r["Name"] in names], f, Dumper=Dumper, sort_keys=False, allow_unicode=True)

        _replace(cache, stamp, write)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--study", type=Path, default=ROOT, help="study root holding the derived stores")
    parser.add_argument("--rename", action="append", default=[], metavar="OLD=NEW", help="report renamed in sources.yml")
    parser.add_argument("--apply", action="store_true", help="rewrite the stores (default: report only)")
    args = parser.parse_args(argv)

    from segment_all_documents import load_parameters

    renames = dict(pair.split("=", 1) for pair in args.rename)
    sources = yaml.safe_load((ROOT / "_data/corpus/sources.yml").read_text(encoding="utf-8"))
    names = {s["Name"] for s in sources}
    if set(renames.values()) - names or set(renames) & names:
        raise SystemExit("--rename needs OLD to be absent from sources.yml and NEW to be in it.")
    params = load_parameters(ROOT)
    files_root = ROOT / params["root"]
    absent = [s["Name"] for s in sources if not _source_file(s, files_root).is_file()]
    if absent:
        raise SystemExit(f"Fetch these reports first (scripts/fetch_sources.py): {', '.join(absent)}")

    with (args.study / "_data/corpus/chunks.yml").open(encoding="utf-8") as f:
        chunks = yaml.load(f, Loader=Loader) or []
    stored = {r["unit_id"]: r["text"] for r in chunks}
    current = current_units(sources, files_root, params)
    keep = units_to_keep(stored, current, renames)

    rows = summary_by_report(stored, keep, current, renames)
    print(f"{'report':70} stored  kept dropped   new")
    for r in rows:
        print(f"{r['report']:70} {r['stored']:6} {r['kept']:5} {r['dropped']:7} {r['new']:5}")
    print(f"{len(stored)} units stored, {len(keep)} kept, {len(current) - len(set(keep.values()))} to extract and embed.")

    stores = owned_stores(args.study)
    for path in stores:
        ids = pq.read_table(path, columns=["unit_id"])["unit_id"].to_pylist()
        drop = sum(1 for u in ids if u not in keep)
        print(f"{path.relative_to(args.study)}: {drop} of {len(ids)} rows to remove")
    if not args.apply:
        print("Nothing changed. Pass --apply to rewrite these stores.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for path in stores:
        done = clear_parquet(path, keep, renames, stamp)
        print(f"{path.relative_to(args.study)}: {'rewritten' if done else 'nothing to change'}")
    # A report stored under its new name, with every unit current, needs no segmenting.
    changed = {Path(r["report"]).stem for r in rows if r["dropped"] or r["new"]} | set(renames)
    if any(r["unit_id"] not in keep or report_name(r["unit_id"]) in changed for r in chunks):
        clear_chunk_stores(args.study, chunks, keep, changed, stamp)
    print(f"Done. The previous files are kept as *.before-clear-{stamp}.")
    return 0


def _source_file(src: Mapping[str, Any], files_root: Path) -> Path:
    from _compute.fetch import segment_target

    target = segment_target(name=src["Name"], filename=src.get("filename"), kind=src.get("kind", "pdf"))
    return files_root / target["segment_path"]


if __name__ == "__main__":
    raise SystemExit(main())
