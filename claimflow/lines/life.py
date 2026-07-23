"""Life line — FIRST-PASS DRAFT (PLAN.md multi-line scope).

Core fields only (death / maturity / rider events). Nominee verification,
assignment, and payout logic are NOT modelled — fleshed out in its own pass.
High-stakes: policy number, life-assured name, event date, claimant name.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import ClassVar

from claimflow.models.base_claim import BaseClaim, CitedField, Field
from claimflow.refdata import load_checklist, load_routing_rules

from .base import LineProfile


class LifeEventType(str, Enum):
    DEATH = "death"
    MATURITY = "maturity"
    CRITICAL_ILLNESS_RIDER = "critical_illness_rider"
    DISABILITY_RIDER = "disability_rider"
    OTHER = "other"


class LifeClaim(BaseClaim):
    """DRAFT: core life claim intake fields."""

    HIGH_STAKES_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {"policy_number", "life_assured_name", "event_date", "claimant_name"}
    )
    REQUIRED_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {
            "policy_number",
            "claimant_name",
            "life_assured_name",
            "event_type",
            "event_date",
        }
    )

    # policy / claimant (usually the nominee)
    policy_number: CitedField[str] = Field(default_factory=CitedField)
    insurer_name: CitedField[str] = Field(default_factory=CitedField)
    claimant_name: CitedField[str] = Field(default_factory=CitedField)
    contact_phone: CitedField[str] = Field(default_factory=CitedField)
    contact_email: CitedField[str] = Field(default_factory=CitedField)

    # life assured / event
    life_assured_name: CitedField[str] = Field(default_factory=CitedField)
    event_type: CitedField[LifeEventType] = Field(default_factory=CitedField)
    event_date: CitedField[date] = Field(default_factory=CitedField)
    cause_of_event: CitedField[str] = Field(default_factory=CitedField)
    nominee_name: CitedField[str] = Field(default_factory=CitedField)
    relationship_to_life_assured: CitedField[str] = Field(default_factory=CitedField)
    sum_assured: CitedField[Decimal] = Field(default_factory=CitedField)


LIFE = LineProfile(
    id="life",
    display_name="Life (DRAFT)",
    schema=LifeClaim,
    duplicate_key=("policy_number", "event_type", "life_assured_name"),
    event_date_field="event_date",
    checklist=load_checklist("life"),
    routing_rules=load_routing_rules("life"),
)
