"""Stage 6 routing + acknowledgement models (PLAN.md Stage 6).

Deterministic outputs only. A `RoutingDecision` assigns a department queue and a triage
severity — it is NOT a reserve, price, or coverage decision (PLAN.md §1). An
`Acknowledgement` is deliberately minimal (reference number + missing-document list) and
`sent=False`: it is drafted here, not sent on receipt (PLAN.md Stage 6).
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class RoutingDecision(BaseModel):
    department_id: str
    department_name: str
    severity: str                              # low | medium | high (triage priority, NOT a reserve)
    matched_rule: int                          # index of the first matching rule; -1 = no line/default fallback
    reasons: list[str] = Field(default_factory=list)  # human-readable why (audit trail)


class Acknowledgement(BaseModel):
    reference_number: str
    line_of_business: str
    missing_documents: list[str] = Field(default_factory=list)  # from completeness.missing_required
    body_text: str = ""                        # rendered template — ref no. + missing docs ONLY
    sent: bool = False                         # DEFERRED: prepared now, sent later after triage
