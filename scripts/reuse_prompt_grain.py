#!/usr/bin/env python3
"""Link an existing B or C extract/embed into a prompt-by-k variant folder.

CIP-0004. A combined ``set`` (prompt plus ``n_vq``) owns ``02_extract`` onward,
so referia leaves those stores absent until the variant runs. This helper
places the already-written B or C extracts, phrases, caches and stage records
as links, then records ``02_extract`` and ``02_embed`` input hashes so the
folder can become current after a run that starts at ``03_cluster``.

It does not extract or embed. Run the grain folder with ``--from 03_cluster``.
A later ``--refresh`` of extract or embed would write through the links and
mutate the source variant; do not do that.

Usage::

    .venv/bin/python scripts/reuse_prompt_grain.py prompt_b_k60
    .venv/bin/python scripts/reuse_prompt_grain.py --all-phase1
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from referia.assess.variants import (  # noqa: E402
    VARIANT_FILENAME,
    load_study_stages,
    load_variants,
    prepare_variants,
    record_stage_inputs,
    stage_input_hashes,
    variant_folder,
)

# Combined names and the prompt folder whose stores they reuse.
GRAIN_SOURCES = {
    "prompt_b_k60": "prompt_b",
    "prompt_b_k90": "prompt_b",
    "prompt_b_k105": "prompt_b",
    "prompt_b_k120": "prompt_b",
    "prompt_c_k60": "prompt_c",
    "prompt_c_k90": "prompt_c",
    "prompt_c_k105": "prompt_c",
    "prompt_c_k120": "prompt_c",
}

# Relative paths that already exist in the source prompt folder.
REUSE_PATHS = (
    "_data/corpus/extracts.parquet",
    "_data/corpus/phrases.parquet",
    "_data/02_extract/_extract_cache.parquet",
    "_data/02_embed/_embed_cache.parquet",
    "_runs/records/02_extract.parquet",
    "_runs/records/02_embed.parquet",
)

REUSE_STAGES = ("02_extract", "02_embed")


class ReuseError(RuntimeError):
    """The grain folder cannot reuse the declared source stores."""


def source_for(name: str) -> str:
    try:
        return GRAIN_SOURCES[name]
    except KeyError as exc:
        raise ReuseError(
            f"{name!r} is not a combined prompt-by-k variant; "
            f"known: {', '.join(GRAIN_SOURCES)}"
        ) from exc


def _declared_prompt(study: Path, name: str) -> str:
    variant = next((v for v in load_variants(study) if v.name == name), None)
    if variant is None:
        raise ReuseError(f"{name!r} is not declared in variants.yml")
    prompt = (variant.set.get("02_extract") or {}).get("prompt_variant")
    if not prompt:
        raise ReuseError(f"{name!r} does not change prompt_variant")
    return str(prompt)


def _link(src: Path, dest: Path) -> None:
    if not src.exists():
        raise ReuseError(f"source store is missing: {src}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink() or dest.exists():
        dest.unlink()
    dest.symlink_to(os.path.relpath(src, dest.parent))


def reuse_prompt_grain(study: Path, name: str, *, build: bool = True) -> Path:
    """Build *name* if asked, then link the source prompt's extract and embed stores."""
    study = study.expanduser().resolve()
    source_name = source_for(name)
    prompt = _declared_prompt(study, name)
    source = variant_folder(study, source_name)
    if not (source / "variant.yml").is_file():
        raise ReuseError(f"{source_name} has no variant folder at {source}")

    source_params = yaml.safe_load(
        (source / "_data" / "02_extract" / "parameters.yml").read_text()
    )[0]
    if source_params.get("prompt_variant") != prompt:
        raise ReuseError(
            f"{source_name} prompt is {source_params.get('prompt_variant')!r}, "
            f"not {prompt!r}"
        )

    if build:
        prepare_variants(study, [name])
        load_study_stages(study)

    folder = variant_folder(study, name)
    if not (folder / "variant.yml").is_file():
        raise ReuseError(f"{name} has no variant folder; build it first")

    dest_params = yaml.safe_load(
        (folder / "_data" / "02_extract" / "parameters.yml").read_text()
    )[0]
    if dest_params.get("prompt_variant") != prompt:
        raise ReuseError(
            f"{name} extract parameters name {dest_params.get('prompt_variant')!r}, "
            f"not {prompt!r}"
        )

    for rel in REUSE_PATHS:
        _link(source / rel, folder / rel)

    phrases = folder / "_data" / "corpus" / "phrases.parquet"
    if phrases.resolve() != (source / "_data" / "corpus" / "phrases.parquet").resolve():
        raise ReuseError(f"{name} phrases do not resolve to {source_name}")

    run_id = f"reuse-{source_name}"
    previous = (
        yaml.safe_load((folder / VARIANT_FILENAME).read_text()) or {}
    ).get("stage_inputs") or {}
    for stage in REUSE_STAGES:
        hashes = stage_input_hashes(folder, stage)
        prior = previous.get(stage) or {}
        # A second call after 03_cluster has run must not look like a refresh:
        # recording extract/embed as recomputed would mark the cluster stage stale.
        already_current = (
            prior.get("inputs") == hashes and not prior.get("stale")
        )
        recorded = record_stage_inputs(
            folder,
            stage,
            run_id,
            hashes,
            refreshed=not already_current,
            recomputed=not already_current,
        )
        if not recorded and not already_current:
            raise ReuseError(f"{name}: could not record {stage} inputs")
    return folder


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="combined variant names")
    parser.add_argument(
        "--all-phase1",
        action="store_true",
        help="reuse stores for prompt_b_k60, prompt_b_k90, prompt_c_k60, prompt_c_k90",
    )
    parser.add_argument(
        "--all-k105",
        action="store_true",
        help="reuse stores for prompt_b_k105 and prompt_c_k105",
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--no-build",
        action="store_true",
        help="do not call prepare_variants; the folder must already exist",
    )
    args = parser.parse_args(argv)
    names = list(args.names)
    if args.all_phase1:
        names.extend(
            ["prompt_b_k60", "prompt_b_k90", "prompt_c_k60", "prompt_c_k90"]
        )
    if args.all_k105:
        names.extend(["prompt_b_k105", "prompt_c_k105"])
    # Preserve order, drop duplicates.
    names = list(dict.fromkeys(names))
    if not names:
        parser.error("name a combined variant, or pass --all-phase1 or --all-k105")
    for name in names:
        folder = reuse_prompt_grain(args.root, name, build=not args.no_build)
        print(f"{name}: reused {source_for(name)} extract/embed in {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
