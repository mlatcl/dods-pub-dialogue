"""Pure helpers for keeping ``02_embed`` aligned with ``02_extract`` (CIP-0002).

Separates ``extraction_phrases`` (live merged phrases from ``02_extract``) from
``embedded_phrases`` (cached phrases carrying embedding vectors) and migrates
existing ``_embed_cache.parquet`` stores without re-calling the embedding API
where phrase text is unchanged.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Tuple

import numpy as np
import pandas as pd
from vongole.functions.phrases import merge_phrase_lists


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    try:
        res = pd.isna(value)
        if isinstance(res, (bool, np.bool_)):
            return bool(res)
    except Exception:
        pass
    return False


def phrase_text(item: Any) -> str:
    """Return stripped phrase text from a phrase dict or bare string."""
    if _is_missing(item):
        return ""
    if isinstance(item, Mapping):
        raw = item.get("phrase")
        if _is_missing(raw) or not str(raw).strip():
            raw = item.get("text")
        return "" if _is_missing(raw) else str(raw).strip()
    if isinstance(item, str):
        return item.strip()
    return ""


def has_valid_embedding(item: Any) -> bool:
    """Return True when ``item`` carries a non-empty finite numeric ``embedding``."""
    if not isinstance(item, Mapping):
        return False
    vec = item.get("embedding")
    if vec is None or isinstance(vec, (str, bytes, Mapping)):
        return False
    try:
        arr = np.asarray(vec, dtype=float)
    except (TypeError, ValueError):
        return False
    return arr.ndim == 1 and arr.size > 0 and bool(np.all(np.isfinite(arr)))


def as_phrase_list(value: Any) -> List[Dict[str, Any]]:
    """Normalise a stored phrase cell (list, tuple, object ndarray, or None) to dicts."""
    if _is_missing(value) or isinstance(value, (str, bytes, Mapping)):
        return []
    if isinstance(value, np.ndarray):
        items = value.tolist()
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        return []
    out: List[Dict[str, Any]] = []
    for item in items:
        if _is_missing(item):
            continue
        if isinstance(item, Mapping):
            out.append(dict(item))
        elif isinstance(item, str) and item.strip():
            out.append({"phrase": item.strip()})
    return out


def embed_unit_out_of_date(extraction_phrases: Any, embedded_phrases: Any) -> bool:
    """Return True when a unit's cached ``embedded_phrases`` do not match ``extraction_phrases``.

    Empty units (no extracted phrases and no cached embedded phrases) are not
    out of date. Units whose phrase texts differ in content, count, or order,
    or whose non-empty phrases lack valid vectors, are out of date.
    """
    ext = as_phrase_list(extraction_phrases)
    emb = as_phrase_list(embedded_phrases)
    ext_texts = [phrase_text(p) for p in ext if phrase_text(p)]
    emb_texts = [phrase_text(p) for p in emb if phrase_text(p)]
    if ext_texts != emb_texts:
        return True
    if ext_texts and not all(has_valid_embedding(p) for p in emb if phrase_text(p)):
        return True
    return False


def current_embedded_phrases(extraction_phrases: Any, embedded_phrases: Any) -> List[Dict[str, Any]]:
    """The unit's extracted phrases that already have a vector, in extraction order.

    Phrases the extraction no longer has are dropped, so a unit with nothing
    extracted gives an empty list. Identifiers come from the extraction; the
    vectors are the cached objects, neither copied nor converted.
    """
    vectors: Dict[str, Any] = {}
    for item in as_phrase_list(embedded_phrases):
        text = phrase_text(item)
        if text and text not in vectors and has_valid_embedding(item):
            vectors[text] = item["embedding"]
    return [
        {**item, "embedding": vectors[phrase_text(item)]}
        for item in as_phrase_list(extraction_phrases)
        if phrase_text(item) in vectors
    ]


def reconcile_unit_embedded_phrases(
    extraction_phrases: Any,
    cached_phrases: Any,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Copy existing vectors onto current ``extraction_phrases`` where phrase text matches."""
    current = as_phrase_list(extraction_phrases)
    cached = as_phrase_list(cached_phrases)
    vectors: Dict[str, List[float]] = {}
    for item in cached:
        txt = phrase_text(item)
        if txt and has_valid_embedding(item) and txt not in vectors:
            vectors[txt] = [float(x) for x in np.asarray(item["embedding"], dtype=float).tolist()]

    reconciled: List[Dict[str, Any]] = []
    reused = 0
    missing = 0
    for item in current:
        clean = {k: v for k, v in item.items() if k != "embedding"}
        txt = phrase_text(clean)
        vec = vectors.get(txt) if txt else None
        if vec is not None:
            clean["embedding"] = list(vec)
            reused += 1
        elif txt:
            missing += 1
        reconciled.append(clean)

    return reconciled, {
        "reused": reused,
        "missing": missing,
        "cached_before": len(cached),
    }


def migrate_embed_cache_frame(
    extracts: pd.DataFrame,
    cache: pd.DataFrame,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Migrate ``_embed_cache.parquet`` to ``embedded_phrases`` aligned with ``extracts``."""
    ext_df = extracts.reset_index() if "unit_id" not in extracts.columns else extracts.copy()
    cache_df = cache.reset_index() if "unit_id" not in cache.columns else cache.copy()
    if "unit_id" not in ext_df.columns:
        raise ValueError("extracts frame has no unit_id column")
    if "unit_id" not in cache_df.columns:
        raise ValueError("cache frame has no unit_id column")

    has_embedded_col = "embedded_phrases" in cache_df.columns
    has_legacy_col = "extraction_phrases" in cache_df.columns
    cached_by_unit: Dict[str, Any] = {}
    notes_by_unit: Dict[str, Any] = {}
    for _, crow in cache_df.iterrows():
        uid = str(crow["unit_id"])
        phrases_val = None
        if has_embedded_col and not _is_missing(crow["embedded_phrases"]):
            phrases_val = crow["embedded_phrases"]
        elif has_legacy_col and not _is_missing(crow["extraction_phrases"]):
            phrases_val = crow["extraction_phrases"]
        cached_by_unit[uid] = phrases_val
        if "embed_notes" in cache_df.columns:
            notes_by_unit[uid] = crow["embed_notes"]

    rows: List[Dict[str, Any]] = []
    total_reused = 0
    total_missing = 0
    units_out_of_date = 0
    seen_units: set[str] = set()

    for _, erow in ext_df.iterrows():
        uid = str(erow["unit_id"])
        seen_units.add(uid)
        merged = merge_phrase_lists(
            concern_phrases=erow.get("concern_phrases"),
            benefit_phrases=erow.get("benefit_phrases"),
        )
        reconciled, stats = reconcile_unit_embedded_phrases(
            merged, cached_by_unit.get(uid)
        )
        stale = embed_unit_out_of_date(merged, reconciled)
        total_reused += stats["reused"]
        total_missing += stats["missing"]
        if stale:
            units_out_of_date += 1
        rows.append(
            {
                "unit_id": uid,
                "embedded_phrases": reconciled,
                "embed_notes": notes_by_unit.get(uid, None),
                "refresh_embed": bool(stale),
            }
        )

    dropped_units = len(set(cached_by_unit) - seen_units)
    out_df = pd.DataFrame(
        rows,
        columns=["unit_id", "embedded_phrases", "embed_notes", "refresh_embed"],
    )
    report: Dict[str, Any] = {
        "units": len(out_df),
        "vectors_reused": total_reused,
        "phrases_needing_embed": total_missing,
        "units_out_of_date": units_out_of_date,
        "dropped_units": dropped_units,
        "legacy_column_migrated": bool(has_legacy_col and not has_embedded_col),
    }
    return out_df, report
