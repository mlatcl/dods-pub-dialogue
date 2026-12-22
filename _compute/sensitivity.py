"""Candidate: corpus and metadata sensitivity (write-up Robustness section)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from _compute.clusters import as_matrix
from _compute.distance import _ground_cost_from_metric
from analysis.corpus_sensitivity import (
    KindData,
    build_checks,
    parse_number_list,
    run_checks,
)
from analysis.emd import emd_distance_matrix


def _doc_name(doc_id: str) -> str:
    """``2016_EA_Nanotechnology_and_Environment.pdf`` → the metadata ``Name``."""
    return Path(str(doc_id)).stem


def build_doc_labels(
    doc_ids: Sequence[str],
    *,
    primary_field: str = "technology",
    split_field: str = "technology_data_split",
    meta_names: Sequence[Any] = (),
    meta_technologies: Sequence[Any] = (),
    meta_technologies_data_split: Sequence[Any] = (),
    technologies: Sequence[Any] = (),
    technologies_data_split: Sequence[Any] = (),
) -> Dict[str, Dict[str, str]]:
    """Build ``labels[field][doc_id]`` from declared DOA columns (no file I/O).

    By default ``11_corpus_sensitivity`` passes per-record ``technologies`` and
    ``technologies_data_split`` inherited through ``codebook.parquet`` (seeded
    from ``00_fetch``'s ``corpus_metadata.yml``). Callers may also pass
    explicit ``meta_names``, ``meta_technologies``, and
    ``meta_technologies_data_split`` vectors when overriding report labels
    in-memory without re-fitting ``codebook.parquet``.
    """
    unique_docs = sorted({str(d) for d in doc_ids})
    fields = [f for f in (primary_field, split_field) if f]
    if not fields:
        return {}

    has_meta = (
        not is_missing_scalar(meta_names)
        and not is_missing_scalar(meta_technologies)
        and len(meta_names) > 0
    )
    by_name: Dict[str, Dict[str, Any]] = {}
    if has_meta:
        split_seq = (
            list(meta_technologies_data_split)
            if not is_missing_scalar(meta_technologies_data_split)
            and len(meta_technologies_data_split) == len(meta_names)
            else [None] * len(meta_names)
        )
        for name, tech, tech_split in zip(meta_names, meta_technologies, split_seq):
            if is_missing_scalar(name):
                continue
            row: Dict[str, Any] = {primary_field: tech}
            if split_field:
                row[split_field] = tech_split if not is_missing_scalar(tech_split) else tech
            by_name[str(name)] = row
    else:
        if is_missing_scalar(technologies) or len(technologies) != len(doc_ids):
            raise ValueError(
                "run_corpus_sensitivity requires either series metadata columns "
                "(meta_names, meta_technologies) or per-record technologies."
            )
        split_seq = (
            list(technologies_data_split)
            if not is_missing_scalar(technologies_data_split)
            and len(technologies_data_split) == len(doc_ids)
            else list(technologies)
        )
        for d, tech, tech_split in zip(doc_ids, technologies, split_seq):
            name = _doc_name(str(d))
            if name not in by_name:
                row = {primary_field: tech}
                if split_field:
                    row[split_field] = tech_split if not is_missing_scalar(tech_split) else tech
                by_name[name] = row

    missing = sorted({_doc_name(d) for d in unique_docs} - set(by_name))
    if missing:
        raise ValueError(
            f"run_corpus_sensitivity: {len(missing)} reports are absent from "
            f"corpus metadata: {', '.join(missing[:5])}"
        )

    labels: Dict[str, Dict[str, str]] = {}
    for f in fields:
        unlabelled = [
            d for d in unique_docs if is_missing_scalar(by_name[_doc_name(d)].get(f))
            or not str(by_name[_doc_name(d)].get(f)).strip()
        ]
        if unlabelled:
            raise ValueError(
                f"run_corpus_sensitivity: field {f!r} is empty for "
                f"{', '.join(sorted(_doc_name(d) for d in unlabelled)[:5])}"
            )
        labels[f] = {d: str(by_name[_doc_name(d)][f]).strip() for d in unique_docs}
    return labels


@candidate(
    "run_corpus_sensitivity",
    Spec(
        inputs={
            "doc_ids": "sequence",
            "kinds": "sequence",
            "cluster_ids": "sequence",
            "concern_centroids": "array",
            "benefit_centroids": "array",
            "meta_names": "sequence",
            "meta_technologies": "sequence",
            "meta_technologies_data_split": "sequence",
            "technologies": "sequence",
            "technologies_data_split": "sequence",
            "technology_field": "str",
            "data_split_technology_field": "str",
            "min_phrases_per_report": "str",
            "relative_prominence_fractions": "str",
            "min_reports_per_tech": "int",
            "crosscut_tech_fraction": "float",
            "ground_metric": "str",
            "n_permutations": "int",
            "seed": "int",
        },
        outputs={
            "corpus_sensitivity_table": "sequence",
            "corpus_sensitivity_parameters_used": "mapping",
        },
        effect="pure-seeded",
    ),
    note=(
        "Write-up Robustness: phrase floors, prominence thresholds, thin "
        "technologies and the alternative technology coding; labels supplied "
        "via DOA series/row columns with zero direct file I/O."
    ),
)
def run_corpus_sensitivity(
    doc_ids: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    concern_centroids: Any,
    benefit_centroids: Any,
    meta_names: Sequence[Any] = (),
    meta_technologies: Sequence[Any] = (),
    meta_technologies_data_split: Sequence[Any] = (),
    technologies: Sequence[Any] = (),
    technologies_data_split: Sequence[Any] = (),
    technology_field: str = "technology",
    data_split_technology_field: str = "technology_data_split",
    min_phrases_per_report: str = "20,50,100",
    relative_prominence_fractions: str = "0.25,0.5,0.75",
    min_reports_per_tech: int = 3,
    crosscut_tech_fraction: float = 0.5,
    ground_metric: str = "cosine",
    n_permutations: int = 999,
    seed: int = 0,
) -> Dict[str, Any]:
    """Re-evaluate distance and shared-structure headlines on corpus variants."""
    if is_missing_scalar(doc_ids) or is_missing_scalar(kinds) or len(doc_ids) == 0:
        raise ValueError(
            "run_corpus_sensitivity requires doc_ids and kinds from "
            "_data/corpus/codebook.parquet (run Fit k-means by kind and Save on 03_cluster first)."
        )
    if (
        is_missing_scalar(cluster_ids)
        or is_missing_scalar(concern_centroids)
        or is_missing_scalar(benefit_centroids)
        or len(cluster_ids) == 0
    ):
        raise ValueError(
            "run_corpus_sensitivity requires cluster_ids and centroids from "
            "_data/corpus/codebook.parquet (run 03_cluster first)."
        )

    primary = clean_str(technology_field, "technology")
    split = clean_str(data_split_technology_field, allow_empty=True)
    metric = clean_str(ground_metric, "cosine")
    docs = sorted({str(d) for d in doc_ids})
    labels = build_doc_labels(
        docs,
        primary_field=primary,
        split_field=split,
        meta_names=meta_names,
        meta_technologies=meta_technologies,
        meta_technologies_data_split=meta_technologies_data_split,
        technologies=technologies,
        technologies_data_split=technologies_data_split,
    )

    d_idx = {d: i for i, d in enumerate(docs)}
    centroids = {"concern": as_matrix(concern_centroids), "benefit": as_matrix(benefit_centroids)}
    counts = {k: np.zeros((len(docs), c.shape[0]), dtype=float) for k, c in centroids.items()}
    for d, k_raw, cid_raw in zip(doc_ids, kinds, cluster_ids):
        k = str(k_raw)
        cid = int(cid_raw)
        if k in counts and 0 <= cid < counts[k].shape[1]:
            counts[k][d_idx[str(d)], cid] += 1.0

    kind_data = {
        k: KindData(
            doc_ids=docs,
            counts=counts[k],
            emd=emd_distance_matrix(counts[k], _ground_cost_from_metric(centroids[k], metric), max_workers=4),
        )
        for k in ("concern", "benefit")
    }

    floors = parse_number_list(min_phrases_per_report, int)
    fractions = parse_number_list(relative_prominence_fractions, float)
    checks = build_checks(
        primary_field=primary,
        split_field=split,
        min_phrases=floors,
        prominence_fractions=fractions,
        min_reports_per_tech=int(min_reports_per_tech),
    )
    rows: List[Dict[str, Any]] = run_checks(
        checks,
        kind_data,
        labels,
        crosscut_tech_fraction=float(crosscut_tech_fraction),
        n_permutations=int(n_permutations),
        seed=int(seed),
    )
    return {
        "corpus_sensitivity_table": rows,
        "corpus_sensitivity_parameters_used": {
            "technology_field": primary,
            "data_split_technology_field": split,
            "min_phrases_per_report": floors,
            "relative_prominence_fractions": fractions,
            "min_reports_per_tech": int(min_reports_per_tech),
            "crosscut_tech_fraction": float(crosscut_tech_fraction),
            "ground_metric": metric,
            "n_permutations": int(n_permutations),
            "seed": int(seed),
            "n_reports": len(docs),
        },
    }
