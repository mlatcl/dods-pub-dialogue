"""AI vs non-AI prominence gaps (write-up fingerprint section)."""

from __future__ import annotations

from typing import Any, Dict, Hashable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

VALID_SIGMA2_RULES = ("constrained", "harder", "softer", "hard")


def select_lens_arm(
    kind: str,
    *,
    lens_run: int = 0,
    sigma2_rule: str = "constrained",
    soft_weight_arms: Optional[Mapping[str, Any]] = None,
    lens_headline: Optional[Mapping[str, Any]] = None,
    lens_runs: Optional[Sequence[Mapping[str, Any]]] = None,
    lens_arm_names: Optional[Mapping[str, Any]] = None,
    fallback_names: Optional[Sequence[Any]] = None,
    fallback_weights: Any = None,
) -> Tuple[List[str], np.ndarray]:
    """Return ``(lens_names, soft_weights_matrix)`` for ``(kind, lens_run, sigma2_rule)``.

    ``lens_run = 0`` selects the headline lens mapping; ``lens_run >= 1`` selects
    ``lens_runs[lens_run - 1]``. Column order matches the stored ``lens_arm_names``
    entry when present, otherwise the explicit key order of the run's mapping.
    """
    try:
        run_idx = int(lens_run)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"lens_run must be an integer, got {lens_run!r}") from exc
    if run_idx < 0:
        raise ValueError(f"lens_run must be >= 0, got {run_idx}")

    rule = str(sigma2_rule).strip() if sigma2_rule is not None else "constrained"
    if not rule:
        rule = "constrained"
    if rule not in VALID_SIGMA2_RULES:
        raise ValueError(
            f"Unsupported sigma2_rule {rule!r}; expected one of {VALID_SIGMA2_RULES}."
        )

    arm_key = f"run{run_idx}/{rule}"
    run_key = f"run{run_idx}"

    has_arms = (
        isinstance(soft_weight_arms, Mapping)
        and kind in soft_weight_arms
        and isinstance(soft_weight_arms[kind], Mapping)
        and len(soft_weight_arms[kind]) > 0
    )
    if not has_arms:
        if (
            run_idx == 0
            and rule == "constrained"
            and fallback_names is not None
            and len(fallback_names) > 0
            and fallback_weights is not None
        ):
            names = [str(x) for x in fallback_names]
            mat = np.asarray(fallback_weights, dtype=float)
            if mat.ndim != 2 or mat.shape[1] != len(names):
                raise ValueError(
                    f"Fallback soft weights for {kind!r} have shape {mat.shape}, "
                    f"expected (*, {len(names)})."
                )
            return names, mat
        raise ValueError(
            f"select_lens_arm({kind!r}, lens_run={run_idx}, sigma2_rule={rule!r}) "
            "requires soft_weight_arms from _data/corpus/lenses.yml."
        )

    kind_arms = soft_weight_arms[kind]
    if arm_key not in kind_arms:
        available = sorted(str(k) for k in kind_arms.keys())
        raise ValueError(
            f"soft_weight_arms[{kind!r}] has no arm {arm_key!r}; "
            f"available: {available}."
        )
    mat = np.asarray(kind_arms[arm_key], dtype=float)

    names: List[str] = []
    if (
        isinstance(lens_arm_names, Mapping)
        and kind in lens_arm_names
        and isinstance(lens_arm_names[kind], Mapping)
        and run_key in lens_arm_names[kind]
    ):
        names = [str(x) for x in lens_arm_names[kind][run_key]]
    elif run_idx == 0:
        if isinstance(lens_headline, Mapping) and len(lens_headline) > 0:
            names = [str(k) for k in lens_headline.keys()]
        elif fallback_names is not None and len(fallback_names) > 0:
            names = [str(x) for x in fallback_names]
        else:
            raise ValueError(
                f"Cannot resolve headline lens names for {kind!r} (run 0)."
            )
    else:
        if (
            lens_runs is None
            or run_idx > len(lens_runs)
            or not isinstance(lens_runs[run_idx - 1], Mapping)
        ):
            n_avail = 0 if lens_runs is None else len(lens_runs)
            raise ValueError(
                f"lens_run={run_idx} out of range for {kind!r} "
                f"(have {n_avail} free runs in {kind}_lens_runs)."
            )
        names = [str(k) for k in lens_runs[run_idx - 1].keys()]

    if mat.ndim != 2 or mat.shape[1] != len(names):
        raise ValueError(
            f"Weight matrix for {kind!r} arm {arm_key!r} has shape {mat.shape}, "
            f"which does not match {len(names)} lens names."
        )
    return names, mat


def technology_weighted_baseline(
    prominence: Mapping[Hashable, Mapping[Hashable, float]],
    *,
    exclude: Hashable,
    clusters: Sequence[Hashable],
) -> Dict[Hashable, float]:
    """Equal weight over non-excluded technologies."""
    techs = [t for t in prominence.keys() if t != exclude]
    if not techs:
        return {c: 0.0 for c in clusters}
    return {
        c: float(np.mean([prominence[t].get(c, 0.0) for t in techs]))
        for c in clusters
    }


def pooled_baseline(
    tech_counts: Mapping[Hashable, Mapping[Hashable, float]],
    *,
    exclude: Hashable,
    clusters: Sequence[Hashable],
) -> Dict[Hashable, float]:
    """Pool phrase counts across non-excluded technologies."""
    totals = {c: 0.0 for c in clusters}
    for tech, counts in tech_counts.items():
        if tech == exclude:
            continue
        for c, v in counts.items():
            totals[c] = totals.get(c, 0.0) + float(v)
    s = sum(totals.values())
    if s <= 0:
        return {c: 0.0 for c in clusters}
    return {c: totals.get(c, 0.0) / s for c in clusters}


def gaps_pp(
    ai_share: Mapping[Hashable, float],
    baseline: Mapping[Hashable, float],
    clusters: Sequence[Hashable],
) -> Dict[Hashable, float]:
    """Percentage-point gaps (AI − baseline) × 100."""
    return {
        c: 100.0 * (float(ai_share.get(c, 0.0)) - float(baseline.get(c, 0.0)))
        for c in clusters
    }
