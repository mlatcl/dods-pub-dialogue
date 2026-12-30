"""Multiverse configuration product (write-up Robustness)."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence


def _split_csv(spec: str) -> List[str]:
    return [p.strip() for p in spec.split(",") if p.strip()]


def multiverse_representations(
    variants: Sequence[Mapping[str, Any]],
    *,
    primary_k: int,
    primary_prompt: str,
) -> List[Dict]:
    """Representation arms: the primary run, then one per entry of ``variants.yml``.

    A variant inherits the primary ``k`` (``03_cluster.n_vq``) and prompt
    (``02_extract.prompt_variant``) unless its ``set`` changes them.
    """
    representations = [{"name": "primary", "k": int(primary_k), "prompt": primary_prompt}]
    for variant in variants:
        changes = variant.get("set") or {}
        representations.append(
            {
                "name": str(variant["name"]),
                "k": int(changes.get("03_cluster", {}).get("n_vq", primary_k)),
                "prompt": changes.get("02_extract", {}).get("prompt_variant", primary_prompt),
            }
        )
    return representations


def enumerate_multiverse_configs(
    representations: Sequence[Mapping[str, Any]],
    *,
    n_lens_runs: int = 5,
    sigma2_rules: Sequence[str] | str = ("constrained", "harder", "softer", "hard"),
    baselines: Sequence[str] | str = ("technology_weighted", "pooled"),
    crosscut_thresholds: Sequence[float] | str = (0.4, 0.5, 0.6),
) -> List[Dict]:
    """Build the Cartesian product described in the write-up.

    Each representation (from :func:`multiverse_representations`) is crossed
    with lens_run × σ² × baseline × crosscut threshold. Twelve representations
    give 1,440 configurations; the CIP-0003 star of five gave 600. These
    counts are for the primary AI comparison only (CIP-0005).
    """
    if isinstance(sigma2_rules, str):
        sigma2_rules = _split_csv(sigma2_rules)
    if isinstance(baselines, str):
        baselines = _split_csv(baselines)
    if isinstance(crosscut_thresholds, str):
        crosscut_thresholds = [float(x) for x in _split_csv(crosscut_thresholds)]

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
                                "representation": rep.get("name", ""),
                                "k": int(rep["k"]),
                                "prompt": rep["prompt"],
                                "lens_run": lens_run,
                                "sigma2_rule": sigma2,
                                "baseline": baseline,
                                "crosscut_threshold": float(thresh),
                            }
                        )
    return configs
