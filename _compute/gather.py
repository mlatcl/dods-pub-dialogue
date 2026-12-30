"""Candidates: gather the multiverse across branches (CIP-0003 Stage 2).

``compute_variant_status`` reads the variant state through referia's
``variant_statuses`` (CIP-0032) and is the only function here that touches the
file system. ``compute_multiverse_gather`` is pure: it takes the three
per-branch stores as aligned sequences, with the source directory of each row,
and returns the findings, the matches and the completeness check. The maths
lives in ``analysis/gather.py``.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from analysis import gather as g
from analysis.comparison import COMPARISONS
from analysis.fingerprint import VALID_SIGMA2_RULES


def _csv(spec: Any, default: str) -> List[str]:
    text = clean_str(spec, default)
    return [p.strip() for p in text.split(",") if p.strip()]


def _present(value: Any) -> bool:
    """A store cell that carries data (the padded rows of a joined frame do not)."""
    if value is None:
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    if type(value).__name__ == "NAType":
        return False
    return True


def _by_branch(source: Sequence[Any], *columns: Sequence[Any]) -> Dict[str, List[Any]]:
    """Group aligned columns by branch, skipping rows without a source or data."""
    out: Dict[str, List[Any]] = {}
    for i, src in enumerate(source if source is not None else []):
        if not _present(src):
            continue
        cells = [col[i] if col is not None and i < len(col) else None for col in columns]
        if not all(_present(c) for c in cells):
            continue
        out.setdefault(g.branch_name(src), []).append(cells)
    return out


LENS_FIELDS = ("concern_lens_headline", "benefit_lens_headline", "concern_lens_runs", "benefit_lens_runs")


def _lens_record(cell: Any) -> Optional[Tuple[Any, Any, Any, Any]]:
    """The four lens fields from a branch's `lenses.yml` cell, or None when absent.

    The cell is the file's list of records; the first record is the singleton row
    04_grain writes.
    """
    record = cell[0] if isinstance(cell, (list, tuple)) and cell else cell
    if not isinstance(record, Mapping) or not all(_present(record.get(f)) for f in LENS_FIELDS):
        return None
    return tuple(record[f] for f in LENS_FIELDS)  # type: ignore[return-value]


def _arms_rows(cell: Any) -> List[Mapping[str, Any]]:
    """The arms rows in a branch's `multiverse_arms.yml` cell.

    The cell is the file's list of records; 10_arms writes one singleton record
    with its rows under `multiverse_arms`.
    """
    records = cell if isinstance(cell, (list, tuple)) else [cell]
    return [
        row
        for record in records
        if isinstance(record, Mapping)
        for row in (record.get("multiverse_arms") or [])
    ]


def _as_mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


@candidate(
    "compute_variant_status",
    Spec(
        inputs={"study_root": "str"},
        outputs={"variant_status": "sequence", "n_variants": "int"},
        effect="read-io",
    ),
    note=(
        "CIP-0032: freshness of each declared variant (current, out_of_date, not_run) "
        "from referia's variant_statuses. Reads the study's run records; no writes."
    ),
)
def compute_variant_status(study_root: str = ".") -> Dict[str, Any]:
    from pathlib import Path

    from referia.assess.variants import variant_statuses

    statuses = variant_statuses(Path(clean_str(study_root, ".")))
    keep = ("name", "declared", "built", "status", "state", "first_changed_stage")
    rows = [{k: s.get(k) for k in keep} for s in statuses]
    return {"variant_status": rows, "n_variants": len(rows)}


@candidate(
    "compute_multiverse_gather",
    Spec(
        inputs={
            "arms_source": "sequence",
            "arms": "sequence",
            "lenses_source": "sequence",
            "lens_rows": "sequence",
            "codebook_source": "sequence",
            "concern_centroids": "sequence",
            "benefit_centroids": "sequence",
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "variant_status": "sequence",
            "headline_findings": "sequence",
            "n_lens_runs": "int",
            "sigma2_rules": "str",
            "baselines": "str",
            "thresholds": "str",
            "comparisons": "str",
            "match_min_cosine": "float",
            "primary_baseline": "str",
            "primary_threshold": "float",
        },
        outputs={
            "multiverse_findings": "sequence",
            "multiverse_matches": "mapping",
            "multiverse_counts": "mapping",
            "multiverse_complete": "bool",
            "multiverse_problems": "sequence",
            "multiverse_primary": "mapping",
            "multiverse_summary": "str",
            "n_branches": "int",
            "n_fingerprint_results": "int",
            "n_cross_cutting_results": "int",
            "n_distance_results": "int",
            "n_temporal_results": "int",
        },
        effect="pure",
    ),
    note=(
        "CIP-0003 Stage 2: match each branch's clusters and lenses to the primary run's by "
        "centred centroid cosine, evaluate the headline findings over every configuration, "
        "and report completeness. Withholds the verdict when a branch is missing or stale, "
        "the cut-off is unset, or a finding does not match the primary run."
    ),
)
def compute_multiverse_gather(
    arms_source: Sequence[Any],
    arms: Sequence[Any],
    lenses_source: Sequence[Any],
    lens_rows: Sequence[Any],
    codebook_source: Sequence[Any],
    concern_centroids: Sequence[Any],
    benefit_centroids: Sequence[Any],
    concern_labels: Sequence[Any],
    benefit_labels: Sequence[Any],
    variant_status: Optional[Sequence[Any]] = None,
    headline_findings: Optional[Sequence[Any]] = None,
    n_lens_runs: int = 5,
    sigma2_rules: str = ",".join(VALID_SIGMA2_RULES),
    baselines: str = "technology_weighted,pooled",
    thresholds: str = "0.4,0.5,0.6",
    match_min_cosine: Optional[float] = None,
    primary_baseline: str = "technology_weighted",
    primary_threshold: float = 0.5,
    comparisons: str = ",".join(COMPARISONS),
) -> Dict[str, Any]:
    n_runs = 5 if is_missing_scalar(n_lens_runs) else int(n_lens_runs)
    grid = {
        "n_lens_runs": n_runs,
        "sigma2_rules": _csv(sigma2_rules, ",".join(VALID_SIGMA2_RULES)),
        "baselines": _csv(baselines, "technology_weighted,pooled"),
        "thresholds": [float(t) for t in _csv(thresholds, "0.4,0.5,0.6")],
        "comparisons": _csv(comparisons, ",".join(COMPARISONS)),
    }
    min_cos = None if is_missing_scalar(match_min_cosine) else float(match_min_cosine)
    choice = {
        "lens_run": 0,
        "sigma2_rule": "constrained",
        "baseline": clean_str(primary_baseline, "technology_weighted"),
        "threshold": 0.5 if is_missing_scalar(primary_threshold) else float(primary_threshold),
    }

    # Freshness of the variants, in declaration order, tells which branches to expect.
    statuses: Dict[str, str] = {}
    declared: List[str] = []
    for s in variant_status if variant_status is not None else []:
        if isinstance(s, Mapping) and s.get("declared", True):
            declared.append(str(s["name"]))
            statuses[str(s["name"])] = str(s.get("status") or "")
    expected_branches = [g.PRIMARY, *declared]

    arms_by = _by_branch(arms_source, arms)
    # `lenses.yml` is a list holding one record (04_grain's singleton row); its cell
    # arrives here under `payload_field`. A branch counts as having lenses only when
    # that record carries all four lens fields.
    lens_by = {
        branch: _lens_record(cells[0][0])
        for branch, cells in _by_branch(lenses_source, lens_rows).items()
        if _lens_record(cells[0][0]) is not None
    }
    code_by = _by_branch(
        codebook_source, concern_centroids, benefit_centroids, concern_labels, benefit_labels
    )

    rows_by = {b: [row for (cell,) in cells for row in _arms_rows(cell)] for b, cells in arms_by.items()}
    findings_in = [f for f in (headline_findings if headline_findings is not None else []) if isinstance(f, Mapping)]

    present = {
        b: {"arms": bool(rows_by.get(b)), "lenses": b in lens_by, "codebook": b in code_by}
        for b in expected_branches
    }
    branch_arms = {
        b: g.index_arms(rows_by[b])
        for b in expected_branches
        if rows_by.get(b)
    }
    counts = g.count_results(branch_arms)
    expected = g.expected_counts(len(expected_branches), grid)

    def branch_data(name: str) -> Dict[str, Any]:
        c_head, b_head, c_runs, b_runs = lens_by[name]
        c_cent, b_cent, c_lab, b_lab = code_by[name][0]
        lenses: Dict[str, Dict[int, Mapping[str, Any]]] = {}
        for kind, head, runs in (("concern", c_head, c_runs), ("benefit", b_head, b_runs)):
            lenses[kind] = {0: _as_mapping(head)}
            for i, mapping in enumerate(runs or [], start=1):
                lenses[kind][i] = _as_mapping(mapping)
        return {
            "centroids": {"concern": g.centroid_matrix(c_cent), "benefit": g.centroid_matrix(b_cent)},
            "labels": {"concern": g._labels(c_lab), "benefit": g._labels(b_lab)},
            "lenses": lenses,
        }

    # The primary run on its own says whether the findings still describe it.
    primary: Dict[str, Any] = {}
    input_problems: List[str] = []
    if min_cos is None:
        input_problems.append("match_min_cosine is not set: choose it from the primary run's similarities")
    elif not 0.0 < min_cos <= 1.0:
        input_problems.append(f"match_min_cosine is {min_cos:g}: it must lie in (0, 1]")
    if all(present[g.PRIMARY].values()):
        primary = g.primary_report(
            findings_in, branch_arms[g.PRIMARY], branch_data(g.PRIMARY), choice, n_runs
        )
        input_problems += [f"finding {f['id']}: {f['problem']}" for f in primary["findings"] if f["problem"]]
    status = g.completeness(
        expected_branches,
        present,
        statuses,
        counts,
        expected,
        n_findings=len(findings_in),
        input_problems=input_problems,
    )

    summary_scalars = {
        "n_branches": len(branch_arms),
        "n_fingerprint_results": sum(counts["fingerprint"].values()),
        "n_cross_cutting_results": sum(counts["cross_cutting"].values()),
        "n_distance_results": sum(counts["distance"].values()),
        "n_temporal_results": sum(counts["temporal"].values()),
    }
    base = {
        "multiverse_counts": {"found": counts, "expected": expected},
        "multiverse_complete": bool(status["complete"]),
        "multiverse_problems": list(status["problems"]),
        "multiverse_primary": primary,
        **summary_scalars,
    }

    # An incomplete gather stores no counts, so none can be read before the
    # branches, the findings and the cut-off are settled.
    if not status["complete"]:
        return {
            "multiverse_findings": [],
            "multiverse_matches": {},
            "multiverse_summary": g.summarise([], status),
            **base,
        }

    data = {b: branch_data(b) for b in expected_branches}
    matches = {
        b: g.match_branch(data[g.PRIMARY], data[b], min_cos, n_runs) for b in expected_branches
    }
    primary_labels = data[g.PRIMARY]["labels"]

    findings = [
        g.evaluate_finding(f, branch_arms, matches, primary_labels, choice)
        for f in findings_in
    ]
    cluster_records = {
        kind: [rec for b in expected_branches if b != g.PRIMARY for rec in matches[b]["clusters"][kind]]
        for kind in g.KINDS
    }
    unmatched = {k: sum(r["match"] is None for r in recs) for k, recs in cluster_records.items()}
    contested = {k: sum(r["contested"] for r in recs) for k, recs in cluster_records.items()}
    return {
        "multiverse_findings": findings,
        "multiverse_matches": {
            "clusters_unmatched": unmatched,
            "clusters_contested": contested,
            "branches": _serialisable(matches, primary_labels),
        },
        "multiverse_summary": g.summarise(findings, status),
        **base,
    }


def _serialisable(matches: Mapping[str, Any], primary_labels: Mapping[str, Sequence[str]]) -> Dict[str, Any]:
    """Name the primary clusters in each match record so the page can show them."""
    out: Dict[str, Any] = {}
    for branch, m in matches.items():
        out[branch] = {
            "clusters": {
                kind: [
                    {
                        "primary": primary_labels[kind][r["index"]] if r["index"] < len(primary_labels[kind]) else None,
                        "match": r["match"],
                        "similarity": r["similarity"],
                        "contested": r["contested"],
                    }
                    for r in recs
                ]
                for kind, recs in m["clusters"].items()
            },
            "lenses": m["lenses"],
        }
    return out
