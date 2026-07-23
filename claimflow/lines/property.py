"""Property line — FIRST-PASS DRAFT (PLAN.md multi-line scope).

Core fields only (home / fire / burglary etc.). Sub-limits, under-insurance,
and contents-vs-structure logic are NOT yet modelled — fleshed out in its own
pass. High-stakes: policy number, loss date, claimant name, risk address.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import ClassVar

from claimflow.models.base_claim import BaseClaim, CitedField, Field
from claimflow.refdata import load_checklist, load_routing_rules

from .base import LineProfile


class Peril(str, Enum):
    FIRE = "fire"
    FLOOD = "flood"
    STORM = "storm"
    EARTHQUAKE = "earthquake"
    BURGLARY = "burglary"
    ESCAPE_OF_WATER = "escape_of_water"
    OTHER = "other"


class PropertyClaim(BaseClaim):
    """DRAFT: core property claim intake fields."""

    HIGH_STAKES_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {"policy_number", "loss_date", "claimant_name", "risk_address"}
    )
    REQUIRED_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {
            "policy_number",
            "claimant_name",
            "contact_phone",
            "risk_address",
            "loss_date",
            "loss_description",
        }
    )

    # policy / claimant
    policy_number: CitedField[str] = Field(default_factory=CitedField)
    insurer_name: CitedField[str] = Field(default_factory=CitedField)
    claimant_name: CitedField[str] = Field(default_factory=CitedField)
    contact_phone: CitedField[str] = Field(default_factory=CitedField)
    contact_email: CitedField[str] = Field(default_factory=CitedField)

    # risk / incident
    risk_address: CitedField[str] = Field(default_factory=CitedField)
    peril: CitedField[Peril] = Field(default_factory=CitedField)
    loss_date: CitedField[date] = Field(default_factory=CitedField)
    loss_description: CitedField[str] = Field(default_factory=CitedField)
    damaged_items: CitedField[str] = Field(default_factory=CitedField)
    estimated_loss_amount: CitedField[Decimal] = Field(default_factory=CitedField)
    fir_or_fire_report_filed: CitedField[bool] = Field(default_factory=CitedField)


PROPERTY = LineProfile(
    id="property",
    display_name="Property (DRAFT)",
    schema=PropertyClaim,
    duplicate_key=("policy_number", "loss_date", "risk_address"),
    event_date_field="loss_date",
    checklist=load_checklist("property"),
    routing_rules=load_routing_rules("property"),
)
