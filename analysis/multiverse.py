"""Multiverse configuration product (write-up Robustness)."""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence


def _split_csv(spec: str) -> List[str]:
    return [p.strip() for p in spec.split(",") if p.strip()]


def enumerate_multiverse_configs(
    *,
    ks: Sequence[int] | str = (60, 75, 90),
    prompts_at_k75: Sequence[str] | str = ("B_broader", "C_no_decon"),
    n_lens_runs: int = 5,
    sigma2_rules: Sequence[str] | str = ("constrained", "harder", "softer", "hard"),
    baselines: Sequence[str] | str = ("technology_weighted", "pooled"),
    crosscut_thresholds: Sequence[float] | str = (0.4, 0.5, 0.6),
) -> List[Dict]:
    """Build the 600-config Cartesian product described in the write-up.

    Representation arms: A_current at each k, plus alt prompts at k=75 only.
    Then × lens_run × σ² × baseline × crosscut threshold.
    """
    if isinstance(ks, str):
        ks = [int(x) for x in _split_csv(ks)]
    if isinstance(prompts_at_k75, str):
        prompts_at_k75 = _split_csv(prompts_at_k75)
    if isinstance(sigma2_rules, str):
        sigma2_rules = _split_csv(sigma2_rules)
    if isinstance(baselines, str):
        baselines = _split_csv(baselines)
    if isinstance(crosscut_thresholds, str):
        crosscut_thresholds = [float(x) for x in _split_csv(crosscut_thresholds)]

    representations: List[Dict] = []
    for k in ks:
        representations.append({"k": int(k), "prompt": "A_current"})
    for prompt in prompts_at_k75:
        representations.append({"k": 75, "prompt": prompt})

    configs: List[Dict] = []
    config_id = 0
    for rep in representations:
        for lens_run in range(1, int(n_lens_runs) + 1):
            for sigma2 in sigma2_rules:
                for baseline in baselines:
                    for thresh in crosscut_thresholds:
                        config_id += 1
                        configs.append(
                            {
                                "config_id": config_id,
                                "k": rep["k"],
                                "prompt": rep["prompt"],
                                "lens_run": lens_run,
                                "sigma2_rule": sigma2,
                                "baseline": baseline,
                                "crosscut_threshold": float(thresh),
                            }
                        )
    return configs
