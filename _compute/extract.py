"""Prompt-variant extraction for 02_extract.

The page keeps one prompt per variant (A_current, B_broader, C_no_decon) per
kind in ``parameters.yml``; ``prompt_variant`` picks which one is sent.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from _compute._candidate import Spec, candidate, clean_str

PROMPT_VARIANTS = ("A_current", "B_broader", "C_no_decon")
# C asks the model to keep technology names, so the tech-term filter must not
# strip them afterwards.
KEEPS_TECH_TERMS = frozenset({"C_no_decon"})


def select_variant_prompt(prompt_variant: str, prompts: Dict[str, Any]) -> str:
    """Return the prompt for ``prompt_variant``; error if it is unknown or blank."""
    variant = clean_str(prompt_variant, "A_current")
    if variant not in PROMPT_VARIANTS:
        raise ValueError(
            f"Unknown prompt_variant {variant!r}; expected one of {PROMPT_VARIANTS}."
        )
    prompt = clean_str(prompts.get(variant))
    if not prompt.strip():
        raise ValueError(f"No prompt text for variant {variant!r}.")
    return prompt


def phrase_count(phrases: Any) -> int:
    """Number of phrases in a stored phrase list (0 for missing or empty)."""
    if phrases is None or isinstance(phrases, (str, bytes)):
        return 0
    try:
        return len(phrases)
    except TypeError:
        return 0


@candidate(
    "llm_extract_variant",
    Spec(
        inputs={
            "text": "str",
            "prompt_variant": "str",
            "prompt_A_current": "str",
            "prompt_B_broader": "str",
            "prompt_C_no_decon": "str",
            "kinds": "sequence",
            "model": "str",
            "temperature": "float",
            "min_words": "int",
            "max_words": "int",
            "max_items": "int",
            "char_cap": "int",
            "tech_words": "sequence",
        },
        outputs="tuple",
        effect="external",
    ),
    note=(
        "Write-up extract pass with the prompt chosen by prompt_variant; "
        "also returns the phrase count and a has-phrases flag for filtering."
    ),
)
def llm_extract_variant(
    text: str,
    *,
    prompt_variant: str = "A_current",
    prompt_A_current: str = "",
    prompt_B_broader: str = "",
    prompt_C_no_decon: str = "",
    max_items: int = 8,
    **kwargs: Any,
) -> Tuple[Dict[str, str], List[Dict[str, Any]], int, bool]:
    """Pick the variant's prompt and run ``llm_extract_phrases``.

    Returns ``(payload, phrases, n_phrases, has_phrases)``.
    """
    import inspect

    from referia.assess.compute.phrases import llm_extract_phrases
    from vongole.functions import phrases as _vphrases

    accepted = set(inspect.signature(_vphrases.llm_extract_phrases).parameters) - {
        "text",
        "prompt_template",
        "max_items",
        "kwargs",
    }
    extra = {k: v for k, v in kwargs.items() if k not in accepted}
    _vphrases.check_extract_kwargs(extra)

    prompt = select_variant_prompt(
        prompt_variant,
        {
            "A_current": prompt_A_current,
            "B_broader": prompt_B_broader,
            "C_no_decon": prompt_C_no_decon,
        },
    )
    if clean_str(prompt_variant, "A_current") in KEEPS_TECH_TERMS:
        kwargs.pop("tech_words", None)
    payload, phrases = llm_extract_phrases(
        text,
        prompt_template=prompt,
        max_items=max_items,
        **kwargs,
    )
    n = phrase_count(phrases)
    return payload, phrases, n, n > 0
