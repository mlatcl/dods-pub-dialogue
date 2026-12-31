"""Study-local candidates that keep ``02_embed`` in step with ``02_extract`` (CIP-0002, CIP-0005)."""

from __future__ import annotations

from typing import Any

from _compute._candidate import Spec, candidate
from analysis.embed_sync import current_embedded_phrases, embed_unit_out_of_date


@candidate(
    "check_embed_out_of_date",
    Spec(
        inputs={
            "extraction_phrases": "any",
            "embedded_phrases": "any",
        },
        outputs="bool",
        effect="pure",
    ),
    note=(
        "CIP-0002: flag units whose live extraction_phrases and cached "
        "embedded_phrases differ in text or lack vectors."
    ),
)
def check_embed_out_of_date(
    extraction_phrases: Any = None,
    embedded_phrases: Any = None,
) -> bool:
    """Return True when ``embedded_phrases`` is out of date relative to ``extraction_phrases``."""
    return embed_unit_out_of_date(extraction_phrases, embedded_phrases)


@candidate(
    "select_current_phrases",
    Spec(
        inputs={
            "extraction_phrases": "any",
            "embedded_phrases": "any",
        },
        outputs="sequence",
        effect="pure",
    ),
    note=(
        "CIP-0005: the cache can hold phrases from an earlier extraction, because "
        "Embed skips a unit whose extraction is now empty."
    ),
)
def select_current_phrases(
    extraction_phrases: Any = None,
    embedded_phrases: Any = None,
) -> list:
    """Return the phrases in ``extraction_phrases`` that have a vector in ``embedded_phrases``."""
    return current_embedded_phrases(extraction_phrases, embedded_phrases)
