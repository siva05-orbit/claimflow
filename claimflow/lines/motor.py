"""Motor own-damage line (PLAN.md Stage 3; docs/extraction_schema.md).

The first fully-specced line. Schema + LineProfile. High-stakes fields:
policy number, loss date, claimant name, vehicle registration number.
"""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from enum import Enum
from typing import ClassVar

from claimflow.models.base_claim import BaseClaim, CitedField, Field
from claimflow.refdata import load_checklist, load_routing_rules

from .base import LineProfile


class CauseOfLoss(str, Enum):
    COLLISION = "collision"
    THEFT_PARTIAL = "theft_partial"
    FIRE = "fire"
    VANDALISM = "vandalism"
    NATURAL_EVENT = "natural_event"
    FALLING_OBJECT = "falling_object"
    OTHER = "other"


class MotorOwnDamageClaim(BaseClaim):
    """Structured motor own-damage claim (intake data only — no coverage or
    quantum judgement; docs/extraction_schema.md §6)."""

    HIGH_STAKES_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {"policy_number", "loss_date", "claimant_name", "vehicle_registration_number"}
    )
    REQUIRED_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {
            "policy_number",
            "claimant_name",
            "contact_phone",
            "vehicle_registration_number",
            "loss_date",
            "loss_location",
            "loss_description",
        }
    )

    # 3.1 Policy identification
    policy_number: CitedField[str] = Field(default_factory=CitedField)
    insurer_name: CitedField[str] = Field(default_factory=CitedField)
    policy_period_start: CitedField[date] = Field(default_factory=CitedField)
    policy_period_end: CitedField[date] = Field(default_factory=CitedField)

    # 3.2 Claimant / insured
    claimant_name: CitedField[str] = Field(default_factory=CitedField)
    policyholder_name: CitedField[str] = Field(default_factory=CitedField)
    relationship_to_policyholder: CitedField[str] = Field(default_factory=CitedField)
    contact_phone: CitedField[str] = Field(default_factory=CitedField)
    contact_email: CitedField[str] = Field(default_factory=CitedField)

    # 3.3 Vehicle
    vehicle_registration_number: CitedField[str] = Field(default_factory=CitedField)
    make: CitedField[str] = Field(default_factory=CitedField)
    model: CitedField[str] = Field(default_factory=CitedField)
    year_of_manufacture: CitedField[int] = Field(default_factory=CitedField)
    engine_number: CitedField[str] = Field(default_factory=CitedField)
    chassis_number: CitedField[str] = Field(default_factory=CitedField)

    # 3.4 Incident / loss
    loss_date: CitedField[date] = Field(default_factory=CitedField)
    loss_time: CitedField[time] = Field(default_factory=CitedField)
    loss_location: CitedField[str] = Field(default_factory=CitedField)
    loss_description: CitedField[str] = Field(default_factory=CitedField)
    cause_of_loss: CitedField[CauseOfLoss] = Field(default_factory=CitedField)
    third_party_involved: CitedField[bool] = Field(default_factory=CitedField)

    # 3.5 Damage
    damage_description: CitedField[str] = Field(default_factory=CitedField)
    vehicle_drivable: CitedField[bool] = Field(default_factory=CitedField)
    estimated_repair_cost: CitedField[Decimal] = Field(default_factory=CitedField)
    preferred_garage: CitedField[str] = Field(default_factory=CitedField)

    # 3.6 Driver at time of loss
    driver_name: CitedField[str] = Field(default_factory=CitedField)
    driving_licence_number: CitedField[str] = Field(default_factory=CitedField)

    # 3.7 Police / legal
    fir_filed: CitedField[bool] = Field(default_factory=CitedField)
    fir_number: CitedField[str] = Field(default_factory=CitedField)
    police_station: CitedField[str] = Field(default_factory=CitedField)


MOTOR = LineProfile(
    id="motor",
    display_name="Motor own-damage",
    schema=MotorOwnDamageClaim,
    duplicate_key=("policy_number", "loss_date", "vehicle_registration_number"),
    event_date_field="loss_date",
    insured_item_field="vehicle_registration_number",
    checklist=load_checklist("motor"),
    routing_rules=load_routing_rules("motor"),
)
