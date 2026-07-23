"""Stage 6 routing tests (PLAN.md Stage 6)."""

from decimal import Decimal

from claimflow.lines.motor import CauseOfLoss, MOTOR, MotorOwnDamageClaim
from claimflow.models.base_claim import Citation, CitedField
from claimflow.models.validation import Finding, Severity, ValidationResult
from claimflow.rules.route import route

RULES = MOTOR.routing_rules


def _cf(value):
    return CitedField(value=value, confidence=0.99, citation=Citation(document_id="body"))


def _dup_validation():
    return ValidationResult(findings=[
        Finding(code="possible_duplicate", severity=Severity.FLAG, message="seen before"),
    ])


def test_plain_cheap_collision_goes_to_general_low():
    claim = MotorOwnDamageClaim(
        third_party_involved=_cf(False),
        cause_of_loss=_cf(CauseOfLoss.COLLISION),
        vehicle_drivable=_cf(True),
        estimated_repair_cost=_cf(Decimal("30000")),
    )
    d = route(claim, None, RULES)
    assert d.department_id == "motor_od_general"
    assert d.severity == "low"


def test_major_loss_by_cost_threshold():
    claim = MotorOwnDamageClaim(
        third_party_involved=_cf(False),
        cause_of_loss=_cf(CauseOfLoss.COLLISION),
        vehicle_drivable=_cf(True),
        estimated_repair_cost=_cf(Decimal("250000")),
    )
    d = route(claim, None, RULES)
    assert d.department_id == "major_loss_desk"
    assert d.severity == "high"


def test_third_party_desk_severity_by_cost():
    claim = MotorOwnDamageClaim(
        third_party_involved=_cf(True),
        cause_of_loss=_cf(CauseOfLoss.COLLISION),
        vehicle_drivable=_cf(True),
        estimated_repair_cost=_cf(Decimal("30000")),
    )
    d = route(claim, None, RULES)
    assert d.department_id == "third_party_desk"
    assert d.severity == "low"  # by_cost -> 30000 is in the low tier


def test_theft_goes_to_theft_desk_high():
    claim = MotorOwnDamageClaim(cause_of_loss=_cf(CauseOfLoss.THEFT_PARTIAL))
    d = route(claim, None, RULES)
    assert d.department_id == "theft_total_loss_desk"
    assert d.severity == "high"


def test_not_drivable_goes_to_theft_desk():
    claim = MotorOwnDamageClaim(
        cause_of_loss=_cf(CauseOfLoss.COLLISION),
        vehicle_drivable=_cf(False),
    )
    d = route(claim, None, RULES)
    assert d.department_id == "theft_total_loss_desk"


def test_duplicate_wins_over_everything():
    # even a theft claim routes to SIU when a duplicate is flagged (first match wins)
    claim = MotorOwnDamageClaim(cause_of_loss=_cf(CauseOfLoss.THEFT_PARTIAL))
    d = route(claim, _dup_validation(), RULES)
    assert d.department_id == "special_investigation"
    assert d.severity == "high"
    assert "possible_duplicate" in d.reasons


def test_unknown_cost_uses_fallback_severity():
    claim = MotorOwnDamageClaim(
        third_party_involved=_cf(False),
        cause_of_loss=_cf(CauseOfLoss.COLLISION),
        vehicle_drivable=_cf(True),
    )  # no estimated_repair_cost
    d = route(claim, None, RULES)
    assert d.department_id == "motor_od_general"
    assert d.severity == "medium"  # severity_when_cost_unknown


def test_bare_claim_falls_to_default():
    # nothing extracted -> conditions unknown -> default rule
    d = route(MotorOwnDamageClaim(), None, RULES)
    assert d.department_id == "motor_od_general"
    assert d.matched_rule == 4  # the default rule index
