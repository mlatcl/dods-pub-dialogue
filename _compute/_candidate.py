"""``@candidate`` decorator and missing-string helpers, ahead of vongole CIP-000A.

When vongole ships ``vongole.candidates`` this module defers to it. Until
then the local fallback runs the full CIP-000A L0 gate — ``Spec.validate()``,
bound-method rejection, shadow checks against ``get_registry()`` and
``lynguine_access_names()``, and ``check_spec_signature`` — and records the
Spec on the function without registering it on ``restricted`` servers.
"""

from __future__ import annotations

import inspect
import math
import types
from typing import Any, Callable, Dict

import numpy as np
from vongole.registry import (
    AdmissionError,
    Spec,
    check_spec_signature,
    get_registry,
    lynguine_access_names,
)


def is_missing_scalar(value: Any) -> bool:
    """True for store-empty scalars (``None``, ``float('nan')``, ``np.nan``, ``pd.NA``).

    vongole CIP-000B omits missing values for ``int``, ``float`` and ``bool``
    inputs with defaults, but deliberately excludes ``str`` because ``""`` can
    be meaningful. Unpopulated ``str`` columns still arrive as ``None`` or
    ``NaN`` before the first save, so candidates use this helper on ``str``
    parameters.
    """
    if value is None:
        return True
    if isinstance(value, (float, np.floating)) and math.isnan(float(value)):
        return True
    if type(value).__name__ == "NAType":
        return True
    return False


def clean_str(value: Any, default: str = "", *, allow_empty: bool = False) -> str:
    """Normalise a ``str`` input that may arrive as ``None`` / ``NaN`` from an empty store."""
    if is_missing_scalar(value):
        return default
    text = str(value).strip()
    if not text and not allow_empty:
        return default
    return text


def _is_bound_method(fn: Callable[..., Any]) -> bool:
    if inspect.ismethod(fn) and getattr(fn, "__self__", None) is not None:
        return True
    return isinstance(fn, types.MethodType)


try:
    from vongole.candidates import candidate  # type: ignore[attr-defined]
except ImportError:
    LOCAL_CANDIDATES: Dict[str, Callable[..., Any]] = {}

    def candidate(name: str, spec: Spec, *, note: str = "") -> Callable:
        def wrap(fn: Callable[..., Any]) -> Callable[..., Any]:
            from vongole.seeds import load_seeds

            spec.validate()
            if _is_bound_method(fn):
                raise AdmissionError(
                    f"Refusing candidate {name!r}: bound methods are not admissible"
                )
            load_seeds()
            if name in get_registry():
                raise AdmissionError(
                    f"Refusing candidate {name!r}: shadows an admitted vongole component"
                )
            if name in lynguine_access_names():
                raise AdmissionError(
                    f"Refusing candidate {name!r}: shadows a lynguine access name"
                )
            check_spec_signature(name, spec, fn)
            if name in LOCAL_CANDIDATES and LOCAL_CANDIDATES[name] is not fn:
                raise AdmissionError(f"Candidate {name!r} is already defined.")
            fn.__candidate__ = {"name": name, "spec": spec, "note": note}
            LOCAL_CANDIDATES[name] = fn
            return fn

        return wrap

__all__ = ["AdmissionError", "Spec", "candidate", "clean_str", "is_missing_scalar"]
