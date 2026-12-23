"""Deterministic technology-term filter (write-up Extracting section)."""

from __future__ import annotations

import re
from typing import Iterable, List, Sequence, Tuple

DEFAULT_TECH_WORDS: List[str] = [
    "ai",
    "artificial intelligence",
    "machine learning",
    "algorithm",
    "nuclear",
    "genetic",
    "genetics",
    "gene editing",
    "gene-edit",
    "nano",
    "nanotech",
    "nanotechnology",
    "genome",
    "genomic",
    "robot",
    "robotic",
    "drone",
    "uav",
    "quantum",
    "gm",
    "gmo",
    "embryo",
    "stem cell",
    "stem-cell",
    "neural",
    "brain-computer",
    "bci",
    "geoengineering",
    "carbon capture",
]


def _word_boundary_pattern(term: str) -> re.Pattern[str]:
    # Allow spaces/hyphens inside multi-word terms and a plural "s"/"es";
    # matches vongole.functions.phrases.phrase_has_term.
    parts = re.split(r"[\s-]+", term.strip())
    inner = r"[\s-]+".join(re.escape(p) for p in parts if p)
    return re.compile(rf"(?<!\w){inner}(?:e?s)?(?!\w)", re.IGNORECASE)


def filter_tech_phrases(
    phrases: Iterable[str],
    tech_words: Sequence[str] | None = None,
) -> Tuple[List[str], List[Tuple[str, str]]]:
    """Drop phrases that still contain technology terms (word-boundary).

    Returns
    -------
    retained, dropped
        ``dropped`` is a list of ``(phrase, matching_term)``.
    """
    words = list(tech_words) if tech_words is not None else list(DEFAULT_TECH_WORDS)
    patterns = [(w, _word_boundary_pattern(w)) for w in words]
    retained: List[str] = []
    dropped: List[Tuple[str, str]] = []
    for phrase in phrases:
        text = str(phrase).strip()
        if not text:
            continue
        hit = None
        for term, pat in patterns:
            if pat.search(text):
                hit = term
                break
        if hit is None:
            retained.append(text)
        else:
            dropped.append((text, hit))
    return retained, dropped
