"""CIP-0003 Stage 2: gather the multiverse across branches (pure logic).

The gather reads, from the primary run and from each variant branch, three
things: the arms rows (``multiverse_arms.yml``), the lens groupings
(``lenses.yml``) and the cluster centroids (``codebook.parquet``). Branches
number their clusters and lenses independently, so a result is compared with
the primary run only after the branch's clusters and lenses have been matched
to the primary's by cosine similarity of centroids. A finding that cannot be
matched is reported as *not found*; it is never counted as holding.

Nothing here opens a file. The compute wrapper in ``_compute/gather.py`` passes
the data in.
"""

from __future__ import annotations

import math
import operator
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

KINDS = ("concern", "benefit")
PRIMARY = "primary"
PRIMARY_DIRECTORIES = ("", ".", "_data/corpus")

HOLDS = "holds"
REVERSES = "reverses"
NOT_FOUND = "not_found"

_OPS = {"gt": operator.gt, "ge": operator.ge, "lt": operator.lt, "le": operator.le}
_LOWER_IS_BETTER = ("lt", "le")

# The analysis choices that vary within each outcome. ``branch`` is an axis for
# every outcome; the others come from the arms rows.
AXES = {
    "lens_gap": ("branch", "lens_run", "sigma2_rule", "baseline"),
    "cluster_gap": ("branch", "baseline"),
    "cross_cutting": ("branch", "threshold"),
    "distance": ("branch",),
    "temporal": ("branch",),
}


# ---------------------------------------------------------------------------
# Branch identity
# ---------------------------------------------------------------------------


def branch_name(source_directory: Any) -> str:
    """Return ``primary`` or the variant name for a ``sourceDirectory`` value.

    The primary store sits at the study root (``.``); a variant store sits at
    ``<name>/_data/corpus`` below ``_variants``.
    """
    text = str(source_directory if source_directory is not None else "").strip()
    text = text.replace("\\", "/").strip("/")
    if text in PRIMARY_DIRECTORIES:
        return PRIMARY
    parts = text.split("/")
    if parts[0] == "_variants" and len(parts) > 1:
        parts = parts[1:]
    return parts[0]


# ---------------------------------------------------------------------------
# Centroids and matching
# ---------------------------------------------------------------------------


def centroid_matrix(raw: Any) -> np.ndarray:
    """Stack a cell of per-cluster vectors into a (clusters, dimensions) array."""
    if raw is None:
        raise ValueError("Missing centroids.")
    rows = [np.asarray(v, dtype=float).ravel() for v in raw]
    if not rows:
        raise ValueError("Empty centroids.")
    return np.vstack(rows)


def _unit_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    return matrix / norms


def lens_centroids(centroids: np.ndarray, lenses: Mapping[str, Any]) -> Tuple[List[str], np.ndarray]:
    """Mean cluster centroid per lens (hard membership).

    ``lenses`` maps a lens name to ``{description, cluster_ids}``.
    """
    names: List[str] = []
    vecs: List[np.ndarray] = []
    for name, spec in lenses.items():
        ids = [int(i) for i in ((spec or {}).get("cluster_ids") or [])]
        if not ids:
            raise ValueError(f"Lens {name!r} has no cluster_ids.")
        if min(ids) < 0 or max(ids) >= centroids.shape[0]:
            raise ValueError(f"Lens {name!r} refers to a cluster outside 0..{centroids.shape[0] - 1}.")
        names.append(str(name))
        vecs.append(centroids[ids].mean(axis=0))
    return names, np.vstack(vecs)


def match_vectors(reference: np.ndarray, other: np.ndarray, min_cosine: float) -> List[Dict[str, Any]]:
    """Match each reference vector to its most similar vector in ``other``.

    Returns one record per reference vector: ``match`` (index into ``other`` or
    ``None`` when the best cosine is below ``min_cosine``) and ``similarity``.
    A vector is matched to its best partner even when another reference vector
    prefers the same partner; ``n_shared_matches`` in the summary reports that.
    """
    sims = _unit_rows(reference) @ _unit_rows(other).T
    out: List[Dict[str, Any]] = []
    for i in range(sims.shape[0]):
        j = int(np.argmax(sims[i]))
        s = float(sims[i, j])
        out.append({"index": i, "match": j if s >= float(min_cosine) else None, "similarity": s})
    return out


def _labels(raw: Any) -> List[str]:
    # A Parquet cell is a numpy array, whose truth value is ambiguous.
    out = []
    for item in raw if raw is not None else []:
        if isinstance(item, Mapping):
            out.append(str(item.get("label") or ""))
        else:
            out.append(str(item))
    return out


# ---------------------------------------------------------------------------
# Arms rows
# ---------------------------------------------------------------------------


def _key(row: Mapping[str, Any]) -> Tuple[Any, ...]:
    return (
        row.get("outcome"),
        row.get("kind"),
        row.get("lens_run"),
        row.get("sigma2_rule"),
        row.get("baseline"),
        row.get("threshold"),
    )


def index_arms(rows: Iterable[Mapping[str, Any]]) -> Dict[Tuple[Any, ...], Mapping[str, Any]]:
    """Index arms rows by (outcome, kind, lens_run, sigma2_rule, baseline, threshold)."""
    return {_key(r): r for r in rows}


def expected_counts(n_branches: int, grid: Mapping[str, Any]) -> Dict[str, Dict[str, int]]:
    """Distinct results expected per outcome and kind across ``n_branches``."""
    n_fp = n_branches * int(grid["n_lens_runs"]) * len(grid["sigma2_rules"]) * len(grid["baselines"])
    n_cc = n_branches * len(grid["thresholds"])
    return {
        "fingerprint": {k: n_fp for k in KINDS},
        "cross_cutting": {k: n_cc for k in KINDS},
        "distance": {k: n_branches for k in KINDS},
        "temporal": {k: n_branches for k in KINDS},
    }


def count_results(branch_arms: Mapping[str, Mapping[Tuple[Any, ...], Any]]) -> Dict[str, Dict[str, int]]:
    """Count distinct non-reference results per outcome and kind over all branches."""
    counts = {o: {k: 0 for k in KINDS} for o in ("fingerprint", "cross_cutting", "distance", "temporal")}
    for arms in branch_arms.values():
        for (outcome, kind, lens_run, *_rest) in arms:
            if outcome == "fingerprint" and lens_run == 0:
                continue
            if outcome in counts and kind in counts[outcome]:
                counts[outcome][kind] += 1
    return counts


# ---------------------------------------------------------------------------
# Matching a whole branch to the primary run
# ---------------------------------------------------------------------------


def match_branch(
    primary: Mapping[str, Any],
    branch: Mapping[str, Any],
    min_cosine: float,
    n_lens_runs: int,
) -> Dict[str, Any]:
    """Match a branch's clusters and lenses to the primary run's.

    Both arguments are mappings with ``centroids`` (kind → matrix) and
    ``lenses`` (kind → ``{run: lens mapping}``, run 0 being the headline
    grouping). Returns ``clusters[kind]`` (list of match records) and
    ``lenses[kind][run]`` (mapping from primary lens name to a record carrying
    the branch's lens name).
    """
    clusters: Dict[str, List[Dict[str, Any]]] = {}
    lens_matches: Dict[str, Dict[int, Dict[str, Dict[str, Any]]]] = {}
    for kind in KINDS:
        clusters[kind] = match_vectors(primary["centroids"][kind], branch["centroids"][kind], min_cosine)
        p_names, p_vecs = lens_centroids(primary["centroids"][kind], primary["lenses"][kind][0])
        lens_matches[kind] = {}
        for run in range(0, int(n_lens_runs) + 1):
            mapping = (branch["lenses"][kind] or {}).get(run)
            if not mapping:
                continue
            b_names, b_vecs = lens_centroids(branch["centroids"][kind], mapping)
            matched = match_vectors(p_vecs, b_vecs, min_cosine)
            lens_matches[kind][run] = {
                p_names[m["index"]]: {
                    "match": b_names[m["match"]] if m["match"] is not None else None,
                    "similarity": m["similarity"],
                }
                for m in matched
            }
    return {"clusters": clusters, "lenses": lens_matches}


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------


def _dig(estimates: Mapping[str, Any], path: str) -> Any:
    node: Any = estimates
    for part in path.split("."):
        if not isinstance(node, Mapping) or part not in node:
            return None
        node = node[part]
    return node


def _number(value: Any) -> Optional[float]:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


def _passes(op: str, value: float, threshold: float) -> bool:
    return bool(_OPS[op](value, threshold))


def _margin(op: str, value: float, threshold: float) -> float:
    return threshold - value if op in _LOWER_IS_BETTER else value - threshold


def _config_label(branch: str, row: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "branch": branch,
        "lens_run": row.get("lens_run"),
        "sigma2_rule": row.get("sigma2_rule"),
        "baseline": row.get("baseline"),
        "threshold": row.get("threshold"),
    }


def validate_finding(finding: Mapping[str, Any]) -> None:
    for field in ("id", "outcome", "kind", "measure", "holds_if"):
        if field not in finding:
            raise ValueError(f"Finding {finding.get('id')!r} lacks {field!r}.")
    if finding["kind"] not in KINDS:
        raise ValueError(f"Finding {finding['id']!r}: kind must be one of {KINDS}.")
    rule = finding["holds_if"]
    if rule.get("op") not in _OPS or _number(rule.get("value")) is None:
        raise ValueError(f"Finding {finding['id']!r}: holds_if needs op in {sorted(_OPS)} and a numeric value.")
    if finding["measure"] in ("lens_gap", "cluster_gap") and not finding.get("items"):
        raise ValueError(f"Finding {finding['id']!r}: measure {finding['measure']} needs items.")


def _axis_kind(finding: Mapping[str, Any]) -> str:
    return finding["measure"] if finding["measure"] in AXES else finding["outcome"]


def _item_values(
    finding: Mapping[str, Any],
    branch: str,
    row: Mapping[str, Any],
    matches: Mapping[str, Mapping[str, Any]],
    primary_labels: Mapping[str, Sequence[str]],
) -> List[Optional[float]]:
    """Values of a lens_gap or cluster_gap finding's items in one configuration."""
    kind = finding["kind"]
    estimates = row.get("estimates") or {}
    values: List[Optional[float]] = []
    if finding["measure"] == "lens_gap":
        run = row.get("lens_run")
        names = list(estimates.get("lens_names") or [])
        gaps = list(estimates.get("lens_gaps_pp") or [])
        table = ((matches.get(branch) or {}).get("lenses", {}).get(kind, {})).get(run, {})
        for item in finding["items"]:
            rec = table.get(item)
            target = rec["match"] if rec else None
            if target is None or target not in names or names.index(target) >= len(gaps):
                values.append(None)
            else:
                values.append(_number(gaps[names.index(target)]))
    else:
        gaps = list(estimates.get("cluster_gaps_pp") or [])
        labels = list(primary_labels[kind])
        recs = (matches.get(branch) or {}).get("clusters", {}).get(kind, [])
        for item in finding["items"]:
            if item not in labels:
                raise ValueError(f"Finding {finding['id']!r}: {item!r} is not a primary {kind} cluster label.")
            rec = recs[labels.index(item)] if labels.index(item) < len(recs) else None
            j = rec["match"] if rec else None
            values.append(_number(gaps[j]) if j is not None and j < len(gaps) else None)
    return values


def evaluate_finding(
    finding: Mapping[str, Any],
    branch_arms: Mapping[str, Mapping[Tuple[Any, ...], Mapping[str, Any]]],
    matches: Mapping[str, Mapping[str, Any]],
    primary_labels: Mapping[str, Sequence[str]],
    primary_choice: Mapping[str, Any],
) -> Dict[str, Any]:
    """Evaluate one finding over every configuration of every branch.

    ``primary_choice`` names the primary run's own configuration
    (``lens_run``, ``sigma2_rule``, ``baseline``, ``threshold``).
    """
    validate_finding(finding)
    outcome, kind, measure = finding["outcome"], finding["kind"], finding["measure"]
    op, thr = finding["holds_if"]["op"], float(finding["holds_if"]["value"])
    reduce_fn = {"min": min, "max": max}[finding.get("reduce", "min")]
    items = finding.get("items") or []

    def reduce_values(values: Sequence[Optional[float]]) -> Tuple[str, Optional[float], Optional[float]]:
        """Status, the value that decides it, and its margin."""
        if not values or any(v is None for v in values):
            found = [v for v in values if v is not None]
            if found and not all(_passes(op, v, thr) for v in found):
                worst = min(found, key=lambda v: _margin(op, v, thr))
                return REVERSES, worst, _margin(op, worst, thr)
            return NOT_FOUND, None, None
        worst = min(values, key=lambda v: _margin(op, v, thr))
        ok = all(_passes(op, v, thr) for v in values)
        return (HOLDS if ok else REVERSES), worst, _margin(op, worst, thr)

    results: List[Dict[str, Any]] = []
    for branch, arms in branch_arms.items():
        for row in arms.values():
            if row.get("outcome") != outcome or row.get("kind") != kind:
                continue
            if outcome == "fingerprint" and row.get("lens_run") == 0:
                continue
            if measure in ("lens_gap", "cluster_gap"):
                values = _item_values(finding, branch, row, matches, primary_labels)
            else:
                v = _dig(row.get("estimates") or {}, measure)
                if isinstance(v, (list, tuple)):
                    nums = [_number(x) for x in v]
                    v = reduce_fn([x for x in nums if x is not None]) if any(x is not None for x in nums) else None
                values = [_number(v)]
            status, deciding, margin = reduce_values(values)
            results.append(
                {
                    **_config_label(branch, row),
                    "status": status,
                    "value": deciding,
                    "margin": margin,
                    "values": values,
                }
            )

    if measure == "cluster_gap":
        # Cluster gaps do not depend on lens run or σ² rule: keep one row per
        # (branch, baseline) so repeated fingerprint rows are not recounted.
        seen: Dict[Tuple[Any, Any], Dict[str, Any]] = {}
        for r in results:
            seen.setdefault((r["branch"], r["baseline"]), {**r, "lens_run": None, "sigma2_rule": None})
        results = list(seen.values())

    counts = {s: sum(1 for r in results if r["status"] == s) for s in (HOLDS, REVERSES, NOT_FOUND)}
    primary_value = _primary_value(finding, branch_arms, matches, primary_labels, primary_choice, reduce_fn)
    return {
        "id": finding["id"],
        "group": finding.get("group"),
        "statement": finding.get("statement"),
        "outcome": outcome,
        "kind": kind,
        "measure": measure,
        "items": list(items),
        "holds_if": dict(finding["holds_if"]),
        "primary": primary_value,
        "primary_text": finding.get("primary_text"),
        "n_configurations": len(results),
        **counts,
        "axis_spreads": axis_spreads(results, AXES.get(_axis_kind(finding), ("branch",))),
        "exceptions": [r for r in results if r["status"] != HOLDS],
    }


def _primary_value(
    finding: Mapping[str, Any],
    branch_arms: Mapping[str, Mapping[Tuple[Any, ...], Mapping[str, Any]]],
    matches: Mapping[str, Mapping[str, Any]],
    primary_labels: Mapping[str, Sequence[str]],
    choice: Mapping[str, Any],
    reduce_fn: Any,
) -> Any:
    """The primary run's own value, from its reference configuration."""
    arms = branch_arms.get(PRIMARY) or {}
    outcome, kind = finding["outcome"], finding["kind"]
    key = (
        outcome,
        kind,
        choice.get("lens_run", 0) if outcome == "fingerprint" else None,
        choice.get("sigma2_rule", "constrained") if outcome == "fingerprint" else None,
        choice.get("baseline") if outcome == "fingerprint" else None,
        choice.get("threshold") if outcome == "cross_cutting" else None,
    )
    row = arms.get(key)
    if row is None:
        return None
    if finding["measure"] in ("lens_gap", "cluster_gap"):
        identity = {PRIMARY: {"clusters": {kind: [{"match": i} for i in range(len(primary_labels[kind]))]}}}
        if finding["measure"] == "lens_gap":
            names = list((row.get("estimates") or {}).get("lens_names") or [])
            identity = {PRIMARY: {"lenses": {kind: {key[2]: {n: {"match": n} for n in names}}}}}
        return _item_values(finding, PRIMARY, row, identity, primary_labels)
    v = _dig(row.get("estimates") or {}, finding["measure"])
    if isinstance(v, (list, tuple)):
        nums = [x for x in (_number(y) for y in v) if x is not None]
        v = reduce_fn(nums) if nums else None
    return _number(v)


def axis_spreads(results: Sequence[Mapping[str, Any]], axes: Sequence[str]) -> Dict[str, Any]:
    """How far each analysis choice moves a finding.

    For each axis, the mean margin at each level (over all other choices) and
    the spread of those means. The axis with the largest spread is the choice
    that moves the estimate most. The measure is a marginal main effect; it
    does not look for interactions.
    """
    out: Dict[str, Any] = {}
    for axis in axes:
        levels: Dict[Any, List[float]] = {}
        for r in results:
            if r.get("margin") is None or r.get(axis) is None:
                continue
            levels.setdefault(r[axis], []).append(float(r["margin"]))
        means = {str(k): float(np.mean(v)) for k, v in levels.items()}
        if len(means) >= 2:
            out[axis] = {"spread": max(means.values()) - min(means.values()), "levels": means}
        elif means:
            out[axis] = {"spread": 0.0, "levels": means}
    return out


def moves_most(spreads: Mapping[str, Mapping[str, Any]]) -> Optional[str]:
    """Return the axis with the largest spread, or ``None`` without a clear one."""
    best = [(v["spread"], a) for a, v in spreads.items() if v.get("spread", 0.0) > 0.0]
    if not best:
        return None
    return max(best)[1]


# ---------------------------------------------------------------------------
# Completeness and summary
# ---------------------------------------------------------------------------


def completeness(
    expected_branches: Sequence[str],
    present: Mapping[str, Mapping[str, bool]],
    statuses: Mapping[str, str],
    counts: Mapping[str, Mapping[str, int]],
    expected: Mapping[str, Mapping[str, int]],
    n_findings: int,
) -> Dict[str, Any]:
    """Whether the gather covers every branch, current, with the expected counts.

    Without any variant, or without findings, there is no multiverse to report,
    so either makes the gather incomplete.

    ``present`` maps a branch to ``{arms, lenses, codebook}`` booleans;
    ``statuses`` maps a variant to its freshness (``current``, ``out_of_date``,
    ``not_run``); the primary run needs no status.
    """
    problems: List[str] = []
    if not any(b != PRIMARY for b in expected_branches):
        problems.append("no variant status: the branches to expect are unknown")
    if not n_findings:
        problems.append("no headline findings")
    for b in expected_branches:
        have = present.get(b) or {}
        missing = [s for s in ("arms", "lenses", "codebook") if not have.get(s)]
        if missing:
            problems.append(f"{b}: missing {', '.join(missing)}")
        if b != PRIMARY and statuses.get(b) != "current":
            problems.append(f"{b}: {statuses.get(b) or 'unknown'}")
    for outcome, kinds in expected.items():
        for kind, n in kinds.items():
            got = counts.get(outcome, {}).get(kind, 0)
            if got != n:
                problems.append(f"{outcome}/{kind}: {got} results, expected {n}")
    return {"complete": not problems, "problems": problems}


def summarise(findings: Sequence[Mapping[str, Any]], status: Mapping[str, Any]) -> str:
    """One short text per gather. No percentages when the gather is incomplete."""
    if not status["complete"]:
        return "Incomplete: " + "; ".join(status["problems"])
    lines = []
    for f in findings:
        total = f["n_configurations"]
        parts = [f"{f['holds']} of {total} hold"]
        if f["reverses"]:
            parts.append(f"{f['reverses']} reverse")
        if f["not_found"]:
            parts.append(f"{f['not_found']} not found")
        most = moves_most(f["axis_spreads"])
        tail = f"; moves it most: {most}" if most else ""
        lines.append(f"{f['id']}: " + ", ".join(parts) + tail)
    return "\n".join(lines)


__all__ = [
    "KINDS",
    "PRIMARY",
    "HOLDS",
    "REVERSES",
    "NOT_FOUND",
    "branch_name",
    "centroid_matrix",
    "lens_centroids",
    "match_vectors",
    "match_branch",
    "index_arms",
    "expected_counts",
    "count_results",
    "evaluate_finding",
    "validate_finding",
    "axis_spreads",
    "moves_most",
    "completeness",
    "summarise",
]
