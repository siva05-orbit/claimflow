"""Structured, safe condition evaluator (PLAN.md Stage 5 checklist + Stage 6 routing).

Conditions are JSON, never free-text `eval`. A condition is either a combinator
(`{"all":[...]}`, `{"any":[...]}`, `{"not":{...}}`) or a leaf
(`{"field":..., "op":"eq|ne|in|present|absent|gt|ge|lt|le", "value":...}`).

The source of field values is either:
  * an extracted `BaseClaim` — a leaf reads `claim.<field>` (a `CitedField`), using its
    `.value` and `.is_missing`; or
  * a plain `Mapping[str, Any]` of already-resolved facts (Stage 6 routing builds this from
    the claim's field values + derived flags like `possible_duplicate`). A key that is
    absent or `None` counts as "not present".

Returns True / False / None. `None` = "can't decide" (e.g. the field wasn't extracted, or a
numeric op got a non-numeric operand); callers treat unknown conservatively.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from claimflow.models.base_claim import BaseClaim

Source = BaseClaim | Mapping[str, Any] | None


def _resolve(source: Source, field: str | None) -> tuple[bool, Any]:
    """Return (present, value) for `field` from either a claim or a facts mapping."""
    if source is None or not field:
        return False, None
    if isinstance(source, Mapping):
        if field not in source:
            return False, None
        val = source[field]
        return val is not None, val
    # BaseClaim path: read the CitedField
    cited = getattr(source, field, None)
    present = cited is not None and not getattr(cited, "is_missing", True)
    if not present:
        return False, None
    val = cited.value
    val = val.value if hasattr(val, "value") else val  # normalise enums
    return True, val


def evaluate_condition(condition: Any, source: Source) -> bool | None:
    if not isinstance(condition, dict):
        return None  # legacy free-text / unrecognised -> unknown

    if "all" in condition:
        results = [evaluate_condition(c, source) for c in condition["all"]]
        if any(r is False for r in results):
            return False
        if any(r is None for r in results):
            return None
        return True

    if "any" in condition:
        results = [evaluate_condition(c, source) for c in condition["any"]]
        if any(r is True for r in results):
            return True
        if any(r is None for r in results):
            return None
        return False

    if "not" in condition:
        r = evaluate_condition(condition["not"], source)
        return None if r is None else not r

    # leaf
    field = condition.get("field")
    op = condition.get("op")
    value = condition.get("value")
    present, actual = _resolve(source, field)

    if op == "present":
        return present
    if op == "absent":
        return not present
    if not present:
        return None  # can't compare a field we don't have

    if op == "eq":
        return actual == value
    if op == "ne":
        return actual != value
    if op == "in":
        return actual in (value or [])
    if op in ("gt", "ge", "lt", "le"):
        try:
            a, b = float(actual), float(value)
        except (TypeError, ValueError):
            return None  # non-numeric operand -> undecidable, never a crash
        return {"gt": a > b, "ge": a >= b, "lt": a < b, "le": a <= b}[op]
    return None
