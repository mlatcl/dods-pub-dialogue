"""Study-local candidate for ``02_embed`` staleness detection (CIP-0002)."""

from __future__ import annotations

from typing import Any

from _compute._candidate import Spec, candidate
from analysis.embed_sync import embed_unit_out_of_date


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
