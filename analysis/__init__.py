"""Write-up-faithful analysis helpers for dods-pub-dialogue.

These modules implement estimators described in the 2026-12-17 dialogue
analyser write-up. They are not a port of pub-dialogue Python; prompts and
tech metadata are taken from that repo as assets only.
"""

from analysis.tech_filter import filter_tech_phrases, DEFAULT_TECH_WORDS
from analysis.shared_structure import (
    relative_prominence,
    cross_cutting_mask,
    coverage_permutation_pvalue,
)
from analysis.emd import cosine_ground_cost, emd_distance_matrix
from analysis.temporal import normalised_entropy, parse_windows
from analysis.multiverse import enumerate_multiverse_configs, multiverse_representations

__all__ = [
    "DEFAULT_TECH_WORDS",
    "filter_tech_phrases",
    "relative_prominence",
    "cross_cutting_mask",
    "coverage_permutation_pvalue",
    "cosine_ground_cost",
    "emd_distance_matrix",
    "normalised_entropy",
    "parse_windows",
    "enumerate_multiverse_configs",
    "multiverse_representations",
]
