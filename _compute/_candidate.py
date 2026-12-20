"""``@candidate`` decorator, ahead of vongole CIP-000A.

When vongole ships ``vongole.candidates`` this module defers to it. Until
then the local fallback runs the same L0 admission checks (Spec validation
and signature match) and records the Spec on the function, but registers
nothing: the functions are callable from scripts and tests, not from a
restricted-profile referia server.
"""

from __future__ import annotations

from typing import Any, Callable, Dict

from vongole.registry import Spec, check_spec_signature

try:
    from vongole.candidates import candidate  # type: ignore[attr-defined]
except ImportError:
    LOCAL_CANDIDATES: Dict[str, Callable[..., Any]] = {}

    def candidate(name: str, spec: Spec, *, note: str = "") -> Callable:
        def wrap(fn: Callable[..., Any]) -> Callable[..., Any]:
            spec.validate()
            check_spec_signature(name, spec, fn)
            if name in LOCAL_CANDIDATES and LOCAL_CANDIDATES[name] is not fn:
                raise ValueError(f"Candidate {name!r} is already defined.")
            fn.__candidate__ = {"name": name, "spec": spec, "note": note}
            LOCAL_CANDIDATES[name] = fn
            return fn

        return wrap

__all__ = ["Spec", "candidate"]
