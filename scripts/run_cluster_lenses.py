#!/usr/bin/env python
"""Run the write-up's cluster → label → lens → PPCA chain outside referia.

Calls the ``_compute`` candidates in order and writes the corpus artefacts
that 05–08 read:

- ``cluster_assignments.parquet``: one row per phrase with its kind-local cluster id
- ``clusters.parquet``: per cluster size, label, description, exemplars, centroid
- ``lenses.yml``: free runs, headline mapping, stability, σ² curve and selections
- ``lens_soft_weights.parquet``: long table of cluster→lens weights per (run, rule)
- ``lens_view.yml``: one row per kind for the 04_grain page

``--stub-llm`` replaces the LLM with a deterministic offline stand-in and, unless
``--out`` is given, writes to ``_data/corpus/stub`` so real artefacts are untouched.
``--view-only`` rebuilds ``lens_view.yml`` from the artefacts already in the output
directory without re-running anything.

Usage::

    .venv/bin/python scripts/run_cluster_lenses.py --stub-llm --sample 3000
    .venv/bin/python scripts/run_cluster_lenses.py            # live, needs OPENAI_API_KEY
    .venv/bin/python scripts/run_cluster_lenses.py --reuse-labels
    .venv/bin/python scripts/run_cluster_lenses.py --view-only
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from _compute import (  # noqa: E402
    kmeans_by_kind,
    llm_group_lenses,
    llm_label_clusters,
    ppca_lens_soft_weights,
)
from analysis.lens_view import lens_view_rows  # noqa: E402

KINDS = ("concern", "benefit")


def stage_params(stage: str) -> Dict[str, Any]:
    data = yaml.safe_load((ROOT / "_data" / stage / "parameters.yml").read_text())
    return dict(data[0] if isinstance(data, list) else data)


def stub_complete(prompt: str, **kwargs: Any) -> str:
    """Offline stand-in: generic labels, round-robin lenses, first-lens repairs."""
    if "Give a short label" in prompt:
        first = re.search(r"^- (.+)$", prompt, re.M)
        text = first.group(1) if first else "cluster"
        return json.dumps({"label": " ".join(text.split()[:5]), "description": text})
    if "Assign each of the following clusters" in prompt:
        ids = [int(m) for m in re.findall(r"^(\d+):", prompt, re.M)]
        lens = re.search(r"^- (.+?):", prompt, re.M).group(1)
        return json.dumps({"assignments": [{"cluster_id": i, "lenses": [lens]} for i in ids]})
    n = int(re.search(r"Below are (\d+) clusters", prompt).group(1))
    names = re.findall(r"^- (.+)$", prompt, re.M) or [f"Stub lens {j}" for j in range(10)]
    return json.dumps({"framing_lenses": [
        {"name": name, "description": "stub", "cluster_ids": list(range(j, n, len(names)))}
        for j, name in enumerate(names)
    ]})


def plain(value: Any) -> Any:
    """Convert numpy containers and scalars to YAML-safe Python objects."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return value.item()
    return value


def load_records(sample: int, seed: int) -> pd.DataFrame:
    raw = pd.read_parquet(ROOT / "_data" / "corpus" / "phrases.parquet")
    frame = pd.DataFrame({
        "phrase_id": raw["phrase_id"].tolist(),
        "phrase": raw["phrase"].tolist(),
        "kind": [str(k).lower() for k in raw["kind"]],
        "doc_id": raw["doc_id"].tolist(),
        "unit_id": raw["unit_id"].tolist(),
        "source_file": raw["filename"].tolist() if "filename" in raw.columns else [""] * len(raw),
        "technology": raw["technology"].tolist(),
        "year": raw["year"].tolist(),
        "embedding": list(raw["embedding"]),
    })
    if sample and sample < len(frame):
        frame = frame.sample(n=sample, random_state=seed).reset_index(drop=True)
    return frame


def clusters_frame(km: Dict[str, Any], labels: Dict[str, Any], n_clusters: int,
                   seed: int) -> pd.DataFrame:
    rows = []
    for kind in KINDS:
        for cid, lab in enumerate(labels[f"{kind}_labels"]):
            rows.append({
                "kind": kind,
                "cluster_id": cid,
                "size": int(km[f"{kind}_sizes"][cid]),
                "label": lab["label"],
                "description": lab["description"],
                "exemplars": list(km[f"{kind}_exemplars"][cid]),
                "centroid": np.asarray(km[f"{kind}_centroids"][cid], dtype=float),
                "n_clusters": n_clusters,
                "seed": seed,
            })
    return pd.DataFrame(rows)


def soft_weights_frame(weights: Dict[str, Any], lenses: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for kind in KINDS:
        run_names = [list(lenses[f"{kind}_lens_headline"])] + [
            list(m) for m in lenses[f"{kind}_lens_runs"]
        ]
        for arm, matrix in weights["soft_weight_arms"][kind].items():
            run_label, rule = arm.split("/")
            run = int(run_label[3:])
            names = run_names[run]
            for cid, row in enumerate(np.asarray(matrix)):
                for j, w in enumerate(row):
                    rows.append({"kind": kind, "run": run, "rule": rule,
                                 "headline": run == 0, "cluster_id": cid,
                                 "lens": names[j], "weight": float(w)})
    return pd.DataFrame(rows)


def write_lens_view(out: Path) -> Path:
    summary = yaml.safe_load((out / "lenses.yml").read_text())
    clusters = pd.read_parquet(out / "clusters.parquet", columns=["kind", "cluster_id", "label", "size"])
    soft = pd.read_parquet(out / "lens_soft_weights.parquet")
    rows = lens_view_rows(summary, clusters.to_dict("records"),
                          soft[soft["run"] == 0].to_dict("records"))
    path = out / "lens_view.yml"
    path.write_text(yaml.safe_dump(plain(rows), sort_keys=False, allow_unicode=True))
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--stub-llm", action="store_true", help="offline LLM stand-in")
    parser.add_argument("--sample", type=int, default=0, help="subsample N phrases")
    parser.add_argument("--reuse-labels", action="store_true",
                        help="reuse clusters.parquet labels when k and seed match")
    parser.add_argument("--n-lens-runs", type=int, default=5)
    parser.add_argument("--sigma2-rules", default="constrained,harder,softer,hard")
    parser.add_argument("--sigma2-steps", type=int, default=25)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--view-only", action="store_true",
                        help="only rebuild lens_view.yml from existing artefacts")
    args = parser.parse_args()

    out = args.out or (ROOT / "_data" / "corpus" / ("stub" if args.stub_llm else ""))
    if args.view_only:
        print(f"wrote {write_lens_view(out)}")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    complete = stub_complete if args.stub_llm else None

    p3, p4 = stage_params("03_cluster"), stage_params("04_grain")
    n_clusters, seed = int(p3.get("n_vq", 75)), int(p3.get("seed", 42))
    model = str(p3.get("label_model", "gpt-4o-mini"))

    t0 = time.time()
    records = load_records(args.sample, seed)
    print(f"[{time.time() - t0:6.1f}s] {len(records)} phrases", flush=True)

    km = kmeans_by_kind(
        records["embedding"].tolist(), records["phrase"].tolist(), records["kind"].tolist(),
        n_clusters=n_clusters, seed=seed, n_init=int(p3.get("kmeans_n_init", 10)),
        n_nearest=int(p3.get("label_n_nearest", 8)),
    )
    assignments = records.drop(columns=["embedding"]).assign(
        cluster_id=km["cluster_ids"],
        global_cluster_id=km["global_cluster_ids"],
    )
    assignments.to_parquet(out / "cluster_assignments.parquet", index=False)
    print(f"[{time.time() - t0:6.1f}s] k-means done → cluster_assignments.parquet", flush=True)

    labels_path = out / "clusters.parquet"
    labels = None
    if args.reuse_labels and labels_path.exists():
        prior = pd.read_parquet(labels_path)
        if (prior["n_clusters"].eq(n_clusters).all() and prior["seed"].eq(seed).all()
                and not args.sample):
            labels = {f"{kind}_labels": prior[prior["kind"] == kind]
                      .sort_values("cluster_id")[["label", "description"]]
                      .to_dict("records") for kind in KINDS}
            print("reusing cluster labels from clusters.parquet", flush=True)
    if labels is None:
        labels = llm_label_clusters(km["concern_exemplars"], km["benefit_exemplars"],
                                    model=model, complete=complete)
    clusters_frame(km, labels, n_clusters, seed).to_parquet(labels_path, index=False)
    print(f"[{time.time() - t0:6.1f}s] labels done → clusters.parquet", flush=True)

    lenses = llm_group_lenses(
        labels["concern_labels"], labels["benefit_labels"],
        km["concern_centroids"], km["benefit_centroids"],
        n_lens_runs=args.n_lens_runs,
        concern_lenses=p4.get("concern_lenses", ""),
        benefit_lenses=p4.get("benefit_lenses", ""),
        model=model, complete=complete,
    )
    print(f"[{time.time() - t0:6.1f}s] lens grouping done", flush=True)

    weights = ppca_lens_soft_weights(
        km["concern_centroids"], km["benefit_centroids"],
        lenses["concern_lens_runs"], lenses["benefit_lens_runs"],
        lenses["concern_lens_headline"], lenses["benefit_lens_headline"],
        sigma2_rules=args.sigma2_rules, sigma2_steps=args.sigma2_steps,
    )
    soft_weights_frame(weights, lenses).to_parquet(out / "lens_soft_weights.parquet", index=False)
    summary = {
        "stub_llm": args.stub_llm,
        "n_phrases": len(records),
        "n_clusters": n_clusters,
        "seed": seed,
        "model": model,
        "headline": {k: lenses[f"{k}_lens_headline"] for k in KINDS},
        "runs": {k: lenses[f"{k}_lens_runs"] for k in KINDS},
        "stability": lenses["lens_stability"],
        "sigma2_selected": weights["sigma2_selected"],
        "sigma2_curve": weights["sigma2_curve"],
    }
    (out / "lenses.yml").write_text(yaml.safe_dump(plain(summary), sort_keys=False))
    write_lens_view(out)
    print(f"[{time.time() - t0:6.1f}s] PPCA done → lenses.yml, lens_soft_weights.parquet, "
          "lens_view.yml", flush=True)
    for kind in KINDS:
        print(f"  {kind}: σ² {weights['sigma2_selected'][kind]}  "
              f"co-membership Jaccard "
              f"{lenses['lens_stability'][kind]['mean_jaccard']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
