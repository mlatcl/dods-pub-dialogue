"""Which reports enter the technology comparisons, and what AI is compared with (CIP-0005)."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

PRIMARY_COMPARISON = "all_other"
COMPARISONS = ("all_other", "excluding_data", "data_only")


def parse_labels(raw: Any) -> List[str]:
    """Labels from a comma-separated string or a sequence; missing gives ``[]``."""
    if raw is None or (isinstance(raw, float) and raw != raw):
        return []
    parts = raw.split(",") if isinstance(raw, str) else list(raw)
    return list(dict.fromkeys(str(p).strip() for p in parts if str(p).strip()))


def compared_mask(technologies: Sequence[Any], excluded: Sequence[str]) -> List[bool]:
    """True for each label that enters the comparisons.

    An excluded label that matches nothing is an error, so that a misspelling
    cannot silently put its reports back.
    """
    labels = [str(t) for t in technologies]
    unknown = [e for e in excluded if e not in set(labels)]
    if unknown:
        raise ValueError(
            f"comparison_excluded_technologies matches no report: {', '.join(unknown)}. "
            f"Labels present: {', '.join(sorted(set(labels)))}."
        )
    return [t not in set(excluded) for t in labels]


def compared_records(
    technologies: Sequence[Any], excluded: Sequence[str], *columns: Sequence[Any]
) -> List[List[Any]]:
    """``technologies`` and each aligned column, without the excluded records."""
    keep = compared_mask(technologies, excluded)
    return [[v for v, ok in zip(col, keep) if ok] for col in (technologies, *columns)]


def reports_by_technology(doc_ids: Sequence[Any], technologies: Sequence[Any]) -> Dict[str, int]:
    """Number of distinct reports with each label."""
    doc_tech: Dict[str, str] = {}
    for d, t in zip(doc_ids, technologies):
        doc_tech.setdefault(str(d), str(t))
    out: Dict[str, int] = {}
    for t in doc_tech.values():
        out[t] = out.get(t, 0) + 1
    return out


def roster_summary(
    doc_ids: Sequence[Any], technologies: Sequence[Any], excluded: Sequence[str]
) -> Dict[str, Any]:
    """The compared reports and domains, for a stage to record beside its results."""
    counts = reports_by_technology(doc_ids, technologies)
    return {
        "n_reports": sum(counts.values()),
        "n_technologies": len(counts),
        "comparison_excluded_technologies": list(excluded),
    }


def comparison_groups(
    technologies: Sequence[Any], *, ai_label: str, data_label: str
) -> Dict[str, List[str]]:
    """Labels AI is compared with, for each comparison.

    ``technologies`` must already lack the excluded labels. Without a
    ``data_label`` there is only the primary comparison.
    """
    others = sorted({str(t) for t in technologies} - {ai_label})
    if not data_label:
        return {PRIMARY_COMPARISON: others}
    groups = {
        PRIMARY_COMPARISON: others,
        "excluding_data": [t for t in others if t != data_label],
        "data_only": [t for t in others if t == data_label],
    }
    empty = [name for name, labels in groups.items() if not labels]
    if empty:
        raise ValueError(
            f"No reports to compare {ai_label!r} with in: {', '.join(empty)} "
            f"(data label {data_label!r}; labels present: {', '.join(others) or 'none'})."
        )
    return groups


def distinct_baselines(comparison: str, baselines: Sequence[str]) -> List[str]:
    """Baselines that give different results for one comparison.

    With one comparison domain, weighting by technology and pooling its phrases
    are the same calculation, so ``data_only`` keeps the first of the two.
    """
    out: List[str] = []
    for b in baselines:
        if (
            comparison == "data_only"
            and b in ("technology_weighted", "pooled")
            and any(x in ("technology_weighted", "pooled") for x in out)
        ):
            continue
        out.append(b)
    return out


def n_distinct_baselines(baselines: Sequence[str], comparisons: Sequence[str]) -> int:
    """Results per lens run and σ² rule, over all comparisons."""
    return sum(len(distinct_baselines(c, baselines)) for c in comparisons)


__all__ = [
    "PRIMARY_COMPARISON",
    "COMPARISONS",
    "parse_labels",
    "compared_mask",
    "compared_records",
    "reports_by_technology",
    "roster_summary",
    "comparison_groups",
    "distinct_baselines",
    "n_distinct_baselines",
]
