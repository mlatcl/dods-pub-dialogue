"""Study-local compute candidates for the write-up's cluster → lens pipeline.

Each function is declared with ``@candidate`` (see ``_candidate.py``) so it
can be admitted under vongole CIP-000A's development profile without
renaming. Maths lives in ``analysis``; these wrappers own the Spec, the
argument coercion and the LLM calls.
"""

from _compute.arms import compute_multiverse_arms
from _compute.clusters import kmeans_by_kind, llm_label_clusters
from _compute.distance import compute_document_emd, document_distance_views
from _compute.embed import check_embed_out_of_date, select_current_phrases
from _compute.extract import llm_extract_variant
from _compute.fetch import (
    check_source_current,
    fetch_source,
    seed_corpus_metadata,
    segment_source,
    segment_target,
    source_presence,
)
from _compute.fingerprint import ai_fingerprint_views, compute_ai_fingerprint
from _compute.gather import compute_multiverse_gather, compute_variant_status
from _compute.lenses import (
    lens_grain_views,
    llm_group_lenses,
    ppca_lens_soft_weights,
)
from _compute.sensitivity import run_corpus_sensitivity
from _compute.shared import compute_shared_structure, shared_structure_views
from _compute.temporal import compute_temporal_dynamics, temporal_dynamics_views

__all__ = [
    "fetch_source",
    "seed_corpus_metadata",
    "check_source_current",
    "segment_source",
    "segment_target",
    "source_presence",
    "kmeans_by_kind",
    "llm_label_clusters",
    "llm_group_lenses",
    "ppca_lens_soft_weights",
    "lens_grain_views",
    "compute_shared_structure",
    "shared_structure_views",
    "compute_document_emd",
    "document_distance_views",
    "check_embed_out_of_date",
    "select_current_phrases",
    "llm_extract_variant",
    "compute_ai_fingerprint",
    "ai_fingerprint_views",
    "compute_temporal_dynamics",
    "temporal_dynamics_views",
    "run_corpus_sensitivity",
    "compute_multiverse_arms",
    "compute_multiverse_gather",
    "compute_variant_status",
]
