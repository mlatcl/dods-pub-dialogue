"""Candidate: the cheap multiverse arms calculated inside one pipeline branch (CIP-0003 Stage 1)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

from _compute._candidate import Spec, candidate, clean_str, is_missing_scalar
from _compute.fingerprint import compute_ai_fingerprint
from analysis.comparison import distinct_baselines
from analysis.fingerprint import VALID_SIGMA2_RULES

KINDS = ("concern", "benefit")


def _csv(spec: Any, default: str) -> List[str]:
    text = clean_str(spec, default)
    return [p.strip() for p in text.split(",") if p.strip()]


def _thresholds(spec: Any) -> List[float]:
    out = [float(p) for p in _csv(spec, "0.4,0.5,0.6")]
    for t in out:
        if not 0.0 < t <= 1.0:
            raise ValueError(f"Cross-cutting threshold {t} must lie in (0, 1].")
    return out


def _row(
    outcome: str,
    kind: str,
    prompt: str,
    k: Optional[int],
    estimates: Mapping[str, Any],
    *,
    lens_run: Optional[int] = None,
    sigma2_rule: Optional[str] = None,
    baseline: Optional[str] = None,
    comparison: Optional[str] = None,
    threshold: Optional[float] = None,
    reference: bool = False,
) -> Dict[str, Any]:
    return {
        "outcome": outcome,
        "kind": kind,
        "prompt": prompt,
        "k": k,
        "lens_run": lens_run,
        "sigma2_rule": sigma2_rule,
        "baseline": baseline,
        "comparison": comparison,
        "threshold": threshold,
        "reference": bool(reference),
        "estimates": dict(estimates),
    }


def _fingerprint_estimates(fp: Mapping[str, Any], baseline: str) -> Dict[str, Any]:
    return {
        "lens_names": list(fp.get("lens_names") or []),
        "lens_gaps_pp": list((fp.get("lens_gaps_pp") or {}).get(baseline) or []),
        "cluster_gaps_pp": list((fp.get("cluster_gaps_pp") or {}).get(baseline) or []),
        "n_ai_reports": fp.get("n_ai_reports"),
        "n_non_ai_reports": fp.get("n_non_ai_reports"),
    }


def cross_cutting_at_threshold(shared: Mapping[str, Any], threshold: float) -> Dict[str, Any]:
    """Re-evaluate the cross-cutting count of one ``shared_structure_for_kind`` result at ``threshold``.

    The coverage permutation test does not use the threshold, so its p-values are carried over.
    """
    n_techs = int(shared.get("n_technologies") or 0)
    counts = [int(c) for c in (shared.get("present_tech_counts") or [])]
    need = int(math.ceil(float(threshold) * n_techs)) if n_techs > 0 else 0
    n_cc = sum(1 for c in counts if c >= need) if need > 0 else 0
    n_clusters = len(counts)
    perm = shared.get("permutation") or {}
    mean_cov = perm.get("mean_coverage") or {}
    return {
        "n_clusters": n_clusters,
        "n_technologies": n_techs,
        "min_techs_required": need,
        "n_cross_cutting": int(n_cc),
        "cross_cutting_fraction": float(n_cc / n_clusters) if n_clusters > 0 else 0.0,
        "coverage_pvalue": perm.get("pvalue"),
        "observed_median_coverage": perm.get("observed_median_coverage"),
        "coverage_mean_pvalue": mean_cov.get("pvalue"),
        "observed_mean_coverage": mean_cov.get("observed"),
    }


def _permanova_summary(res: Any) -> Dict[str, Any]:
    res = res if isinstance(res, Mapping) else {}
    return {
        "n": res.get("n"),
        "n_groups": res.get("n_groups"),
        "r2": res.get("r2"),
        "pseudo_f": res.get("pseudo_f"),
        "pvalue": res.get("pvalue"),
    }


def _distance_estimates(dist: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "n_active_reports": dist.get("n_active_reports"),
        "permanova_ai_vs_non_ai": _permanova_summary(dist.get("permanova_ai_vs_non_ai")),
        "permanova_all_tech": _permanova_summary(dist.get("permanova_all_tech")),
    }


def _temporal_estimates(temp: Mapping[str, Any]) -> Dict[str, Any]:
    windows = temp.get("window_summaries") or []
    return {
        "n_ai_reports": temp.get("n_ai_reports"),
        "window_labels": [str(w.get("window")) for w in windows],
        "window_entropy_kw": [w.get("normalised_entropy_kw") for w in windows],
        "window_entropy_fixed_k": [w.get("normalised_entropy_fixed_k") for w in windows],
        "permanova_windows": _permanova_summary(temp.get("permanova_windows")),
        "permanova_chatgpt_split": _permanova_summary(temp.get("permanova_chatgpt_split")),
    }


def _require_mapping(value: Any, field: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or not value:
        raise ValueError(f"10_arms needs the inherited {field!r}; run and save its stage first.")
    return value


@candidate(
    "compute_multiverse_arms",
    Spec(
        inputs={
            "doc_ids": "sequence",
            "technologies": "sequence",
            "kinds": "sequence",
            "cluster_ids": "sequence",
            "concern_labels": "sequence",
            "benefit_labels": "sequence",
            "soft_weight_arms": "any",
            "concern_lens_headline": "any",
            "benefit_lens_headline": "any",
            "concern_lens_runs": "any",
            "benefit_lens_runs": "any",
            "lens_arm_names": "any",
            "concern_shared": "mapping",
            "benefit_shared": "mapping",
            "concern_distance": "mapping",
            "benefit_distance": "mapping",
            "concern_temporal": "mapping",
            "benefit_temporal": "mapping",
            "prompt_variant": "str",
            "n_lens_runs": "int",
            "sigma2_rules": "str",
            "arm_baselines": "str",
            "arm_crosscut_thresholds": "str",
            "ai_label": "str",
            "data_label": "str",
            "comparison_excluded_technologies": "str",
        },
        outputs={
            "multiverse_arms": "sequence",
            "n_fingerprint_arms": "int",
            "n_cross_cutting_arms": "int",
            "n_reference_arms": "int",
            "arms_parameters_used": "mapping",
        },
        effect="pure",
    ),
    note=(
        "CIP-0003 Stage 1: one row per distinct result in this branch — fingerprints over free "
        "lens runs × σ² rules × baselines × comparisons (CIP-0005), cross-cutting over thresholds, and the inherited "
        "distance and temporal results. Run 0 is written as the reference."
    ),
)
def compute_multiverse_arms(
    doc_ids: Sequence[Any],
    technologies: Sequence[Any],
    kinds: Sequence[Any],
    cluster_ids: Sequence[Any],
    concern_labels: Sequence[Any],
    benefit_labels: Sequence[Any],
    soft_weight_arms: Any = None,
    concern_lens_headline: Any = None,
    benefit_lens_headline: Any = None,
    concern_lens_runs: Any = None,
    benefit_lens_runs: Any = None,
    lens_arm_names: Any = None,
    concern_shared: Optional[Mapping[str, Any]] = None,
    benefit_shared: Optional[Mapping[str, Any]] = None,
    concern_distance: Optional[Mapping[str, Any]] = None,
    benefit_distance: Optional[Mapping[str, Any]] = None,
    concern_temporal: Optional[Mapping[str, Any]] = None,
    benefit_temporal: Optional[Mapping[str, Any]] = None,
    prompt_variant: str = "A_current",
    n_lens_runs: int = 5,
    sigma2_rules: str = ",".join(VALID_SIGMA2_RULES),
    arm_baselines: str = "technology_weighted,pooled",
    arm_crosscut_thresholds: str = "0.4,0.5,0.6",
    ai_label: str = "AI",
    data_label: str = "",
    comparison_excluded_technologies: str = "",
) -> Dict[str, Any]:
    prompt = clean_str(prompt_variant, "A_current")
    k = len(concern_labels) if concern_labels is not None else None
    n_runs = 5 if is_missing_scalar(n_lens_runs) else int(n_lens_runs)
    rules = _csv(sigma2_rules, ",".join(VALID_SIGMA2_RULES))
    baselines = _csv(arm_baselines, "technology_weighted,pooled")
    thresholds = _thresholds(arm_crosscut_thresholds)
    label = clean_str(ai_label, "AI")

    shared = {
        "concern": _require_mapping(concern_shared, "concern_shared"),
        "benefit": _require_mapping(benefit_shared, "benefit_shared"),
    }
    distance = {
        "concern": _require_mapping(concern_distance, "concern_distance"),
        "benefit": _require_mapping(benefit_distance, "benefit_distance"),
    }
    temporal = {
        "concern": _require_mapping(concern_temporal, "concern_temporal"),
        "benefit": _require_mapping(benefit_temporal, "benefit_temporal"),
    }

    def fingerprint(lens_run: int, rule: str) -> Dict[str, Any]:
        return compute_ai_fingerprint(
            doc_ids=doc_ids,
            technologies=technologies,
            kinds=kinds,
            cluster_ids=cluster_ids,
            concern_labels=concern_labels,
            benefit_labels=benefit_labels,
            baselines=",".join(baselines),
            ai_label=label,
            lens_run=lens_run,
            sigma2_rule=rule,
            soft_weight_arms=soft_weight_arms,
            concern_lens_headline=concern_lens_headline,
            benefit_lens_headline=benefit_lens_headline,
            concern_lens_runs=concern_lens_runs,
            benefit_lens_runs=benefit_lens_runs,
            lens_arm_names=lens_arm_names,
            data_label=data_label,
            comparison_excluded_technologies=comparison_excluded_technologies,
        )

    rows: List[Dict[str, Any]] = []
    n_fp = n_cc = 0

    def fingerprint_rows(lens_run: int, rule: str, *, reference: bool = False) -> List[Dict[str, Any]]:
        """One row per kind, comparison and baseline that gives a distinct result."""
        fp = fingerprint(lens_run, rule)
        used.update(fp["fingerprint_parameters_used"])
        return [
            _row(
                "fingerprint", kind, prompt, k, _fingerprint_estimates(by_comparison, b),
                lens_run=lens_run, sigma2_rule=rule, baseline=b, comparison=comparison,
                reference=reference,
            )
            for kind in KINDS
            for comparison, by_comparison in fp[f"{kind}_comparisons"].items()
            for b in distinct_baselines(comparison, baselines)
        ]

    used: Dict[str, Any] = {}
    reference_rows = fingerprint_rows(0, "constrained", reference=True)
    rows.extend(reference_rows)
    n_ref = len(reference_rows)

    for lens_run in range(1, n_runs + 1):
        for rule in rules:
            free_rows = fingerprint_rows(lens_run, rule)
            rows.extend(free_rows)
            n_fp += len(free_rows)

    for kind in KINDS:
        for t in thresholds:
            rows.append(
                _row(
                    "cross_cutting", kind, prompt, k,
                    cross_cutting_at_threshold(shared[kind], t),
                    threshold=t,
                )
            )
            n_cc += 1
        rows.append(_row("distance", kind, prompt, k, _distance_estimates(distance[kind])))
        rows.append(_row("temporal", kind, prompt, k, _temporal_estimates(temporal[kind])))

    return {
        "multiverse_arms": rows,
        "n_fingerprint_arms": n_fp,
        "n_cross_cutting_arms": n_cc,
        "n_reference_arms": n_ref,
        "arms_parameters_used": {
            "prompt": prompt,
            "k": k,
            "lens_runs": list(range(1, n_runs + 1)),
            "sigma2_rules": rules,
            "baselines": baselines,
            "crosscut_thresholds": thresholds,
            "ai_label": label,
            "data_label": used["data_label"],
            "comparisons": used["comparisons"],
            "n_reports": used["n_reports"],
            "n_technologies": used["n_technologies"],
            "comparison_excluded_technologies": used["comparison_excluded_technologies"],
        },
    }
