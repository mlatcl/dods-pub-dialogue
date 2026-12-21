"""Candidate: corpus and metadata sensitivity (write-up Robustness section)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

import numpy as np
import yaml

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


def load_doc_labels(
    metadata_path: str, fields: Sequence[str], doc_ids: Sequence[str]
) -> Dict[str, Dict[str, str]]:
    """``labels[field][doc_id]`` from ``corpus_metadata.yml``, read at compute time.

    Labels come from the editable metadata rather than the technologies baked
    into ``records.parquet``, so relabelling a report needs no re-extraction.
    """
    rows = yaml.safe_load(Path(metadata_path).read_text(encoding="utf-8")) or []
    by_name = {str(r["Name"]): r for r in rows if isinstance(r, Mapping) and r.get("Name")}
    missing = sorted({_doc_name(d) for d in doc_ids} - set(by_name))
    if missing:
        raise ValueError(
            f"run_corpus_sensitivity: {len(missing)} reports are absent from "
            f"{metadata_path}: {', '.join(missing[:5])}"
        )
    labels: Dict[str, Dict[str, str]] = {}
    for f in fields:
        unlabelled = [d for d in doc_ids if is_missing_scalar(by_name[_doc_name(d)].get(f))]
        if unlabelled:
            raise ValueError(
                f"run_corpus_sensitivity: field {f!r} is empty for "
                f"{', '.join(sorted(_doc_name(d) for d in unlabelled)[:5])}"
            )
        labels[f] = {d: str(by_name[_doc_name(d)][f]) for d in doc_ids}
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
            "metadata_path": "str",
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
        effect="read-io",
    ),
    note=(
        "Write-up Robustness: phrase floors, prominence thresholds, thin "
        "technologies and the alternative technology coding; labels read from "
        "corpus_metadata.yml."
    ),
)
def run_corpus_sensitivity(
    doc_ids: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    concern_centroids: Any,
    benefit_centroids: Any,
    metadata_path: str = "_data/corpus/corpus_metadata.yml",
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
            "_data/corpus/records.parquet (run 02_embed first)."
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
    labels = load_doc_labels(
        clean_str(metadata_path, "_data/corpus/corpus_metadata.yml"),
        [f for f in (primary, split) if f],
        docs,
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
            "metadata_path": clean_str(metadata_path),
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
