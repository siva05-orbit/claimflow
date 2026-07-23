"""Health line — FIRST-PASS DRAFT (PLAN.md multi-line scope).

Core fields only. Health carries sensitive personal data, sub-limits, and
network-hospital logic that are NOT yet modelled here — this profile is a
starting point to be fleshed out (and cleared with the DPO) in its own pass.
High-stakes: policy number, patient name, admission date, claimant name.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import ClassVar

from claimflow.models.base_claim import BaseClaim, CitedField, Field
from claimflow.refdata import load_checklist, load_routing_rules

from .base import LineProfile


class HealthClaimType(str, Enum):
    CASHLESS = "cashless"
    REIMBURSEMENT = "reimbursement"


class HealthClaim(BaseClaim):
    """DRAFT: core health claim intake fields."""

    HIGH_STAKES_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {"policy_number", "patient_name", "admission_date", "claimant_name"}
    )
    REQUIRED_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {
            "policy_number",
            "claimant_name",
            "patient_name",
            "contact_phone",
            "hospital_name",
            "admission_date",
            "diagnosis",
        }
    )

    # policy / claimant
    policy_number: CitedField[str] = Field(default_factory=CitedField)
    insurer_name: CitedField[str] = Field(default_factory=CitedField)
    claimant_name: CitedField[str] = Field(default_factory=CitedField)
    contact_phone: CitedField[str] = Field(default_factory=CitedField)
    contact_email: CitedField[str] = Field(default_factory=CitedField)

    # patient
    patient_name: CitedField[str] = Field(default_factory=CitedField)
    relationship_to_policyholder: CitedField[str] = Field(default_factory=CitedField)

    # treatment / hospitalisation
    hospital_name: CitedField[str] = Field(default_factory=CitedField)
    hospital_location: CitedField[str] = Field(default_factory=CitedField)
    admission_date: CitedField[date] = Field(default_factory=CitedField)
    discharge_date: CitedField[date] = Field(default_factory=CitedField)
    diagnosis: CitedField[str] = Field(default_factory=CitedField)
    treatment_description: CitedField[str] = Field(default_factory=CitedField)
    claim_type: CitedField[HealthClaimType] = Field(default_factory=CitedField)
    total_billed_amount: CitedField[Decimal] = Field(default_factory=CitedField)


HEALTH = LineProfile(
    id="health",
    display_name="Health (DRAFT)",
    schema=HealthClaim,
    duplicate_key=("policy_number", "admission_date", "patient_name"),
    event_date_field="admission_date",
    checklist=load_checklist("health"),
    routing_rules=load_routing_rules("health"),
)
