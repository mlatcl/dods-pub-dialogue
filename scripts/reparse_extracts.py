"""Re-parse stored LLM replies in extracts.parquet with the current rules.

Until 2026-12-23 ``llm_extract_phrases`` ignored ``tech_words`` and
``char_cap``, so extracts made before then keep phrases that name a technology,
and units over 4,000 characters were cut short. The raw replies are stored, so
the first fault can be repaired without new LLM calls. The second needs
re-extraction; this script counts those units and can clear them so that
**Extract ... all** on 02_extract runs them again.

Each stored reply goes through ``llm_extract_variant``, the function the page
uses, so phrases, ids and counts match a fresh extraction with that reply.

    python scripts/reparse_extracts.py                # report only
    python scripts/reparse_extracts.py --write        # back up, then rewrite
    python scripts/reparse_extracts.py --write --clear-long

This is a one-off migration, not a pipeline stage. Run it from any directory,
with the referia server stopped: otherwise the server's next Save restores the
old phrases. Any hand edits to stored phrase lists are replaced.

The store does not record which prompt variant produced it. The variant is
taken from ``parameters.yml`` unless ``--variant`` is given. It matters for
C_no_decon, whose phrases are not filtered.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

import pandas as pd
import yaml

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY))

from _compute.extract import PROMPT_VARIANTS, llm_extract_variant, phrase_count  # noqa: E402

KINDS = (("concern", "concerns"), ("benefit", "benefits"))
# Length at which text was cut before char_cap was honoured.
OLD_CHAR_CAP = 4000


def stored_reply(payload: Any, kind: str) -> Optional[str]:
    """The raw reply for ``kind``, or ``None`` when the unit was not extracted."""
    if isinstance(payload, str):
        if not payload.strip():
            return None
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{kind}_payload is not JSON") from exc
    if not isinstance(payload, Mapping):
        return None
    reply = payload.get(kind)
    return None if reply is None else str(reply)


def reparse(
    extracts: pd.DataFrame,
    chunks: Mapping[str, Mapping[str, Any]],
    params: Mapping[str, Any],
    constants: Mapping[str, Any],
    *,
    variant: str,
    clear_long: bool = False,
) -> tuple[pd.DataFrame, Dict[str, Any]]:
    """Return re-parsed ``extracts`` and a report. The input is not changed."""
    if variant not in PROMPT_VARIANTS:
        raise ValueError(f"Unknown variant {variant!r}; expected one of {PROMPT_VARIANTS}.")
    out = extracts.reset_index(drop=True).copy()
    if "unit_id" not in out.columns:
        raise ValueError("extracts have no unit_id column")
    unknown = [u for u in out["unit_id"] if u not in chunks]
    if unknown:
        raise ValueError(
            f"{len(unknown)} extracted units are not in chunks.yml (first: {unknown[0]!r}); "
            "the stores do not match."
        )
    cap = int(params["extraction_text_char_cap"])
    report: Dict[str, Any] = {"units": len(out), "long_units": set()}

    for kind, plural in KINDS:
        payloads, phrases, counts, has = [], [], [], []
        before = after = 0
        for unit_id, payload, old in zip(
            out["unit_id"], out[f"{kind}_payload"], out[f"{kind}_phrases"]
        ):
            reply = stored_reply(payload, kind)
            before += phrase_count(old)
            if reply is None:
                payloads.append(payload)
                phrases.append(old)
                counts.append(pd.NA)
                has.append(pd.NA)
                after += phrase_count(old)
                continue
            unit = chunks[unit_id]
            text = str(unit.get("text") or "")
            if len(text) > OLD_CHAR_CAP and cap != OLD_CHAR_CAP:
                report["long_units"].add(unit_id)
                if clear_long:
                    payloads.append(None)
                    phrases.append(None)
                    counts.append(pd.NA)
                    has.append(pd.NA)
                    continue
            _, new, n, any_phrases = llm_extract_variant(
                text,
                prompt_variant=variant,
                **{f"prompt_{v}": params[f"{kind}_prompt_{v}"] for v in PROMPT_VARIANTS},
                kinds=[kind],
                chunk_id=unit_id,
                doc_id=unit.get("doc_id"),
                filename=unit.get("filename"),
                min_words=int(params["extract_min_words"]),
                max_words=int(params["extract_max_words"]),
                max_items=int(params.get("max_items", 8)),
                tech_words=params["tech_words"],
                char_cap=cap,
                complete=lambda *_a, _reply=reply, **_k: _reply,
                **{f"sentinel_{kind}": constants[f"extract_sentinel_{kind}"]},
            )
            payloads.append(payload)
            phrases.append(new)
            counts.append(n)
            has.append(any_phrases)
            after += n
        out[f"{kind}_payload"] = pd.Series(payloads, index=out.index, dtype=object)
        out[f"{kind}_phrases"] = pd.Series(phrases, index=out.index, dtype=object)
        out[f"n_{plural}"] = pd.array(counts, dtype="Int64")
        out[f"has_{plural}"] = pd.array(has, dtype="boolean")
        report[plural] = {"before": before, "after": after}
    return out, report


def _load_rows(path: Path) -> list:
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(path.read_text(encoding="utf-8"), Loader=loader)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=STUDY, help="study root")
    parser.add_argument("--variant", choices=PROMPT_VARIANTS, help="variant the store was made with")
    parser.add_argument("--write", action="store_true", help="rewrite the store (default: report only)")
    parser.add_argument(
        "--clear-long",
        action="store_true",
        help=f"also clear units over {OLD_CHAR_CAP} characters, so they are extracted again",
    )
    args = parser.parse_args(argv)

    corpus = args.root / "_data" / "corpus"
    path = corpus / "extracts.parquet"
    params = _load_rows(args.root / "_data" / "02_extract" / "parameters.yml")[0]
    constants = _load_rows(corpus / "constants.yml")[0]
    chunks = {row["unit_id"]: row for row in _load_rows(corpus / "chunks.yml")}
    variant = args.variant or params["prompt_variant"]

    out, report = reparse(
        pd.read_parquet(path), chunks, params, constants,
        variant=variant, clear_long=args.clear_long,
    )
    print(f"{report['units']} units, parsed as prompt variant {variant}")
    for _, plural in KINDS:
        r = report[plural]
        print(f"{plural}: {r['before']} phrases before, {r['after']} after")
    n_long = len(report["long_units"])
    action = "cleared for re-extraction" if args.clear_long else "need re-extraction (--clear-long)"
    print(f"{n_long} units over {OLD_CHAR_CAP} characters {action}")

    if not args.write:
        print("Report only; nothing written. Use --write to apply.")
        return 0
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"extracts.before-reparse-{stamp}.parquet")
    shutil.copy2(path, backup)
    tmp = path.with_name(f".{path.name}.tmp")
    out.to_parquet(tmp)
    os.replace(tmp, path)
    print(f"Wrote {path}\nBackup {backup}")
    embed_cache = args.root / "_data" / "02_embed" / "_embed_cache.parquet"
    if embed_cache.exists():
        print(
            f"\n02_embed cache {embed_cache} exists.\n"
            "Run python scripts/migrate_embed_cache.py --write to preserve unchanged vectors, "
            "then open 02_embed, run Embed all, and Save."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
