"""Stage 2 classification output (PLAN.md Stage 2).

One cheap model call returns both the intent (the cost gate) and the line of
business (drives which LineProfile Stages 3–6 use). Enum values are kept equal
to the `INTENT_*` constants (state.py) and the line registry ids so the routers
and `get_profile` keep working on the plain string `.value`s.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, field_validator


class Intent(str, Enum):
    NEW_CLAIM = "new_claim"
    FOLLOW_UP = "follow_up"
    DOCUMENT = "document"
    QUERY = "query"
    SPAM = "spam"


class LineOfBusiness(str, Enum):
    MOTOR = "motor"
    HEALTH = "health"
    PROPERTY = "property"
    LIFE = "life"
    UNDETERMINED = "undetermined"   # equals lines.LINE_UNDETERMINED


class ClassificationResult(BaseModel):
    """Structured result the LLM (or the dev stand-in) returns for classify."""

    intent: Intent
    intent_confidence: float = 0.0
    line_of_business: LineOfBusiness = LineOfBusiness.UNDETERMINED
    line_confidence: float = 0.0
    rationale: str = ""

    @field_validator("intent_confidence", "line_confidence")
    @classmethod
    def _clamp(cls, v: float) -> float:
        return min(1.0, max(0.0, float(v)))


class DocumentTypeResult(BaseModel):
    """Stage 5 — which checklist document an attachment is (via the LLM port).

    `doc_id` is a checklist document id, or "unclassified" when none fits."""

    doc_id: str = "unclassified"
    confidence: float = 0.0

    @field_validator("confidence")
    @classmethod
    def _clamp(cls, v: float) -> float:
        return min(1.0, max(0.0, float(v)))
