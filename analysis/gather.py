"""CIP-0003 Stage 2: gather the multiverse across branches (pure logic).

The gather reads, from the primary run and from each variant branch, three
things: the arms rows (``multiverse_arms.yml``), the lens groupings
(``lenses.yml``) and the cluster centroids (``codebook.parquet``). Branches
number their clusters and lenses independently, so a result is compared with
the primary run only after the branch's clusters and lenses have been matched
one-to-one to the primary's by cosine similarity of centred centroids. A finding
that cannot be matched is reported as *not found*; it is never counted as holding.

The findings are claims about the primary run, so no verdict is given until they
agree with the primary run that the branches share.

Nothing here opens a file. The compute wrapper in ``_compute/gather.py`` passes
the data in.
"""

from __future__ import annotations

import math
import operator
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment

from analysis.comparison import COMPARISONS, PRIMARY_COMPARISON, n_distinct_baselines

KINDS = ("concern", "benefit")
PRIMARY = "primary"
PRIMARY_DIRECTORIES = ("", ".", "_data/corpus")

HOLDS = "holds"
REVERSES = "reverses"
NOT_FOUND = "not_found"

_OPS = {"gt": operator.gt, "ge": operator.ge, "lt": operator.lt, "le": operator.le}
_LOWER_IS_BETTER = ("lt", "le")

# Half a unit in the second decimal, the precision the primary values are recorded to.
PRIMARY_TOLERANCE = 0.006
N_LARGEST_CLUSTER_GAPS = 10

# Measures of one named lens or cluster (CIP-0003, open question 9).
ITEM_MEASURES = ("lens_gap", "cluster_gap")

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


def centred(centroids: np.ndarray) -> np.ndarray:
    """Centroids less their mean, the part that every cluster shares.

    Uncentred phrase embeddings all point in a similar direction, and averaging
    clusters into a lens strengthens that, so unrelated lenses look alike.
    """
    return centroids - centroids.mean(axis=0, keepdims=True)


def similarity_matrix(reference: np.ndarray, other: np.ndarray) -> np.ndarray:
    """Cosine similarity of each reference row (rows) to each other row (columns)."""
    return _unit_rows(reference) @ _unit_rows(other).T


def match_vectors(reference: np.ndarray, other: np.ndarray, min_cosine: float) -> List[Dict[str, Any]]:
    """Match reference vectors one-to-one to vectors in ``other``.

    The pairs chosen have the highest total similarity among those that reach
    ``min_cosine``. Returns one record per reference vector:

    - ``match``: index into ``other``, or ``None`` when it is not found;
    - ``similarity``: cosine with its match, or with the nearest vector when
      not found;
    - ``contested``: not found although some vector reaches ``min_cosine``,
      because every such vector was matched to another reference vector.
    """
    sims = similarity_matrix(reference, other)
    allowed = sims >= float(min_cosine)
    # A pair below the cut-off is worth nothing, so it never displaces one above it.
    rows, cols = linear_sum_assignment(np.where(allowed, sims, 0.0), maximize=True)
    partner = {int(i): int(j) for i, j in zip(rows, cols) if allowed[i, j]}
    out: List[Dict[str, Any]] = []
    for i in range(sims.shape[0]):
        j = partner.get(i)
        out.append(
            {
                "index": i,
                "match": j,
                "similarity": float(sims[i, j] if j is not None else sims[i].max()),
                "contested": j is None and bool(allowed[i].any()),
            }
        )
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
        row.get("comparison"),
    )


def index_arms(rows: Iterable[Mapping[str, Any]]) -> Dict[Tuple[Any, ...], Mapping[str, Any]]:
    """Index arms rows by (outcome, kind, lens_run, sigma2_rule, baseline, threshold, comparison)."""
    return {_key(r): r for r in rows}


def expected_counts(n_branches: int, grid: Mapping[str, Any]) -> Dict[str, Dict[str, int]]:
    """Distinct results expected per outcome and kind across ``n_branches``."""
    n_fp = (
        n_branches
        * int(grid["n_lens_runs"])
        * len(grid["sigma2_rules"])
        * n_distinct_baselines(grid["baselines"], grid["comparisons"])
    )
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
    the branch's lens name). Each branch and kind is centred on its own mean.
    """
    clusters: Dict[str, List[Dict[str, Any]]] = {}
    lens_matches: Dict[str, Dict[int, Dict[str, Dict[str, Any]]]] = {}
    for kind in KINDS:
        p_centroids, b_centroids = centred(primary["centroids"][kind]), centred(branch["centroids"][kind])
        clusters[kind] = match_vectors(p_centroids, b_centroids, min_cosine)
        p_names, p_vecs = lens_centroids(p_centroids, primary["lenses"][kind][0])
        lens_matches[kind] = {}
        for run in range(0, int(n_lens_runs) + 1):
            mapping = (branch["lenses"][kind] or {}).get(run)
            if not mapping:
                continue
            b_names, b_vecs = lens_centroids(b_centroids, mapping)
            matched = match_vectors(p_vecs, b_vecs, min_cosine)
            lens_matches[kind][run] = {
                p_names[m["index"]]: {
                    "match": b_names[m["match"]] if m["match"] is not None else None,
                    "similarity": m["similarity"],
                    "contested": m["contested"],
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
        "comparison": row.get("comparison"),
    }


def validate_finding(finding: Mapping[str, Any]) -> None:
    for field in ("id", "outcome", "kind", "measure", "holds_if", "primary_value"):
        if field not in finding:
            raise ValueError(f"Finding {finding.get('id')!r} lacks {field!r}.")
    if finding["kind"] not in KINDS:
        raise ValueError(f"Finding {finding['id']!r}: kind must be one of {KINDS}.")
    rule = finding["holds_if"]
    if rule.get("op") not in _OPS or _number(rule.get("value")) is None:
        raise ValueError(f"Finding {finding['id']!r}: holds_if needs op in {sorted(_OPS)} and a numeric value.")
    if _number(finding["primary_value"]) is None:
        raise ValueError(f"Finding {finding['id']!r}: primary_value must be a number.")
    if finding["measure"] in ITEM_MEASURES and not isinstance(finding.get("item"), str):
        raise ValueError(f"Finding {finding['id']!r}: measure {finding['measure']} needs one item.")
    if finding.get("comparison") and finding["outcome"] != "fingerprint":
        raise ValueError(f"Finding {finding['id']!r}: only a fingerprint finding has a comparison.")
    if finding.get("comparison") not in (None, *COMPARISONS):
        raise ValueError(f"Finding {finding['id']!r}: comparison must be one of {COMPARISONS}.")


def finding_comparison(finding: Mapping[str, Any]) -> Optional[str]:
    """The AI comparison a fingerprint finding is about; the primary one unless it says."""
    if finding["outcome"] != "fingerprint":
        return None
    return finding.get("comparison") or PRIMARY_COMPARISON


def _axis_kind(finding: Mapping[str, Any]) -> str:
    return finding["measure"] if finding["measure"] in AXES else finding["outcome"]


def _gap(estimates: Mapping[str, Any], kind_labels: Sequence[str], measure: str, item: Optional[str]) -> Optional[float]:
    """The gap of the lens or cluster called ``item`` in one arms row."""
    if measure == "lens_gap":
        names, gaps = list(estimates.get("lens_names") or []), list(estimates.get("lens_gaps_pp") or [])
    else:
        names, gaps = list(kind_labels), list(estimates.get("cluster_gaps_pp") or [])
    if item is None or item not in names or names.index(item) >= len(gaps):
        return None
    return _number(gaps[names.index(item)])


def _matched_gap(
    finding: Mapping[str, Any],
    row: Mapping[str, Any],
    match: Mapping[str, Any],
    primary_labels: Mapping[str, Sequence[str]],
) -> Optional[float]:
    """The finding's gap in one configuration, or ``None`` when its item is not found."""
    kind, item = finding["kind"], finding["item"]
    estimates = row.get("estimates") or {}
    if finding["measure"] == "lens_gap":
        record = ((match.get("lenses") or {}).get(kind) or {}).get(row.get("lens_run"), {}).get(item)
        return _gap(estimates, (), "lens_gap", record["match"] if record else None)
    labels = list(primary_labels[kind])
    if item not in labels:
        raise ValueError(f"Finding {finding['id']!r}: {item!r} is not a primary {kind} cluster label.")
    j = match["clusters"][kind][labels.index(item)]["match"]
    gaps = list(estimates.get("cluster_gaps_pp") or [])
    return _number(gaps[j]) if j is not None and j < len(gaps) else None


def _estimate(finding: Mapping[str, Any], row: Mapping[str, Any]) -> Optional[float]:
    """A finding's value read straight from an arms row; a list is reduced to its min or max."""
    v = _dig(row.get("estimates") or {}, finding["measure"])
    if isinstance(v, (list, tuple)):
        nums = [x for x in (_number(y) for y in v) if x is not None]
        return {"min": min, "max": max}[finding.get("reduce", "min")](nums) if nums else None
    return _number(v)


def evaluate_finding(
    finding: Mapping[str, Any],
    branch_arms: Mapping[str, Mapping[Tuple[Any, ...], Mapping[str, Any]]],
    matches: Mapping[str, Mapping[str, Any]],
    primary_labels: Mapping[str, Sequence[str]],
    primary_choice: Mapping[str, Any],
) -> Dict[str, Any]:
    """Evaluate one finding over every configuration of every branch.

    ``primary_choice`` names the primary run's own configuration
    (``lens_run``, ``sigma2_rule``, ``baseline``, ``threshold``). A fingerprint
    finding is read in its own comparison only.
    """
    validate_finding(finding)
    comparison = finding_comparison(finding)
    outcome, kind, measure = finding["outcome"], finding["kind"], finding["measure"]
    op, thr = finding["holds_if"]["op"], float(finding["holds_if"]["value"])

    results: List[Dict[str, Any]] = []
    for branch, arms in branch_arms.items():
        for row in arms.values():
            if row.get("outcome") != outcome or row.get("kind") != kind:
                continue
            if outcome == "fingerprint" and (
                row.get("lens_run") == 0 or row.get("comparison") != comparison
            ):
                continue
            if measure in ITEM_MEASURES:
                value = _matched_gap(finding, row, matches.get(branch) or {}, primary_labels)
            else:
                value = _estimate(finding, row)
            status = NOT_FOUND if value is None else HOLDS if _passes(op, value, thr) else REVERSES
            results.append(
                {
                    **_config_label(branch, row),
                    "status": status,
                    "value": value,
                    "margin": None if value is None else _margin(op, value, thr),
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
    return {
        "id": finding["id"],
        "group": finding.get("group"),
        "statement": finding.get("statement"),
        "outcome": outcome,
        "kind": kind,
        "measure": measure,
        "comparison": comparison,
        "item": finding.get("item"),
        "holds_if": dict(finding["holds_if"]),
        "primary": primary_value(finding, branch_arms.get(PRIMARY) or {}, primary_labels, primary_choice),
        "primary_text": finding.get("primary_text"),
        "n_configurations": len(results),
        **counts,
        "axis_spreads": axis_spreads(results, AXES.get(_axis_kind(finding), ("branch",))),
        "exceptions": [r for r in results if r["status"] != HOLDS],
    }


# ---------------------------------------------------------------------------
# The primary run on its own
# ---------------------------------------------------------------------------


def _reference_row(
    arms: Mapping[Tuple[Any, ...], Mapping[str, Any]],
    outcome: str,
    kind: str,
    choice: Mapping[str, Any],
    comparison: Optional[str] = None,
) -> Mapping[str, Any]:
    """The arms row of the primary run's own configuration (empty when absent)."""
    fingerprint = outcome == "fingerprint"
    return arms.get(
        (
            outcome,
            kind,
            choice["lens_run"] if fingerprint else None,
            choice["sigma2_rule"] if fingerprint else None,
            choice["baseline"] if fingerprint else None,
            choice["threshold"] if outcome == "cross_cutting" else None,
            (comparison or PRIMARY_COMPARISON) if fingerprint else None,
        )
    ) or {}


def primary_value(
    finding: Mapping[str, Any],
    arms: Mapping[Tuple[Any, ...], Mapping[str, Any]],
    labels: Mapping[str, Sequence[str]],
    choice: Mapping[str, Any],
) -> Optional[float]:
    """The primary run's own value of a finding; ``None`` when its lens or cluster is absent."""
    row = _reference_row(
        arms, finding["outcome"], finding["kind"], choice, finding_comparison(finding)
    )
    if finding["measure"] in ITEM_MEASURES:
        return _gap(row.get("estimates") or {}, labels[finding["kind"]], finding["measure"], finding["item"])
    return _estimate(finding, row)


def _finding_problem(finding: Mapping[str, Any], value: Optional[float]) -> Optional[str]:
    """Why a finding does not describe this primary run, or ``None`` when it does."""
    if value is None:
        what = f"{finding['item']!r} is not in" if finding["measure"] in ITEM_MEASURES else "has no value in"
        return f"{what} the primary run"
    recorded = float(finding["primary_value"])
    if not _passes(finding["holds_if"]["op"], value, float(finding["holds_if"]["value"])):
        return f"does not hold in the primary run (now {value:.4g}, recorded {recorded:.4g})"
    if abs(value - recorded) > PRIMARY_TOLERANCE:
        return f"the primary run now gives {value:.4g}, recorded {recorded:.4g}"
    return None


def _spread_of(values: Sequence[float]) -> Dict[str, Any]:
    v = np.asarray(values, dtype=float)
    if not v.size:
        return {"n": 0}
    return {
        "n": int(v.size),
        "min": float(v.min()),
        "p5": float(np.quantile(v, 0.05)),
        "median": float(np.median(v)),
        "p95": float(np.quantile(v, 0.95)),
        "max": float(v.max()),
    }


def match_calibration(primary: Mapping[str, Any], n_lens_runs: int) -> Dict[str, Any]:
    """Similarities for choosing the cut-off, from the primary run alone.

    Each free lens run is matched one-to-one to run 0 with no cut-off. For each
    kind, ``matched`` summarises the similarities of the pairs and ``others``
    those of every other pair. A useful cut-off lies between the two.
    """
    out: Dict[str, Any] = {}
    for kind in KINDS:
        centroids = centred(primary["centroids"][kind])
        _, reference = lens_centroids(centroids, primary["lenses"][kind][0])
        matched: List[float] = []
        others: List[float] = []
        for run in range(1, int(n_lens_runs) + 1):
            mapping = primary["lenses"][kind].get(run)
            if not mapping:
                continue
            sims = similarity_matrix(reference, lens_centroids(centroids, mapping)[1])
            chosen = np.zeros(sims.shape, dtype=bool)
            chosen[linear_sum_assignment(sims, maximize=True)] = True
            matched.extend(sims[chosen].tolist())
            others.extend(sims[~chosen].tolist())
        out[kind] = {"matched": _spread_of(matched), "others": _spread_of(others)}
    return out


def primary_report(
    findings: Sequence[Mapping[str, Any]],
    arms: Mapping[Tuple[Any, ...], Mapping[str, Any]],
    primary: Mapping[str, Any],
    choice: Mapping[str, Any],
    n_lens_runs: int,
) -> Dict[str, Any]:
    """What the primary run says now, for restating the findings and choosing the cut-off.

    It uses no variant, so it can be read before the variant results are.
    """
    labels = primary["labels"]
    rows = []
    for f in findings:
        validate_finding(f)
        value = primary_value(f, arms, labels, choice)
        problem = _finding_problem(f, value)
        if f["measure"] == "cluster_gap" and list(labels[f["kind"]]).count(f["item"]) > 1:
            problem = f"{f['item']!r} names more than one cluster in the primary run"
        rows.append(
            {
                "id": f["id"],
                "statement": f.get("statement"),
                "recorded": float(f["primary_value"]),
                "value": value,
                "problem": problem,
            }
        )
    lens_gaps: Dict[str, Any] = {}
    cluster_gaps: Dict[str, Any] = {}
    for kind in KINDS:
        estimates = _reference_row(arms, "fingerprint", kind, choice).get("estimates") or {}
        lens_gaps[kind] = [
            {"lens": n, "gap": _number(x)}
            for n, x in zip(estimates.get("lens_names") or [], estimates.get("lens_gaps_pp") or [])
        ]
        named = [
            {"cluster": n, "gap": _number(x)}
            for n, x in zip(labels[kind], estimates.get("cluster_gaps_pp") or [])
        ]
        cluster_gaps[kind] = sorted(named, key=lambda c: -abs(c["gap"] or 0.0))[:N_LARGEST_CLUSTER_GAPS]
    return {
        "findings": rows,
        "lens_gaps": lens_gaps,
        "largest_cluster_gaps": cluster_gaps,
        "matching": match_calibration(primary, n_lens_runs),
    }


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
    input_problems: Sequence[str] = (),
) -> Dict[str, Any]:
    """Whether the gather covers every branch, current, with the expected counts.

    Without any variant, or without findings, there is no multiverse to report,
    so either makes the gather incomplete. ``input_problems`` are faults in the
    findings or the cut-off, listed first because they come first to fix.

    ``present`` maps a branch to ``{arms, lenses, codebook}`` booleans;
    ``statuses`` maps a variant to its freshness (``current``, ``out_of_date``,
    ``not_run``); the primary run needs no status.
    """
    problems: List[str] = list(input_problems)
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
    "centred",
    "match_vectors",
    "match_calibration",
    "primary_report",
    "primary_value",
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
