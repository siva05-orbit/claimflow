"""Stage 4 (Validate) tests (PLAN.md Stage 4). Deterministic checks; never
approves/rejects."""

from datetime import date

from claimflow.adapters.claims_memory import InMemoryClaimsRegistry
from claimflow.lines.motor import MOTOR, MotorOwnDamageClaim
from claimflow.models.base_claim import Citation, CitedField
from claimflow.rules.validate import get_policy_master, get_validation_rules, validate_claim

PM = get_policy_master()
RULES = get_validation_rules()


def _cf(value):
    return CitedField(value=value, confidence=0.99, citation=Citation(document_id="body"))


def _motor(policy="MOT-99887", vehicle="KA01AB1234", loss=date(2026, 7, 1)):
    kwargs = {}
    if policy is not None:
        kwargs["policy_number"] = _cf(policy)
    if vehicle is not None:
        kwargs["vehicle_registration_number"] = _cf(vehicle)
    if loss is not None:
        kwargs["loss_date"] = _cf(loss)
    return MotorOwnDamageClaim(**kwargs)


def _codes(claim, as_of=date(2026, 7, 20), registry=None):
    r = validate_claim(claim, MOTOR, PM, RULES, as_of=as_of, claims_registry=registry)
    return r, [f.code for f in r.findings]


def test_valid_in_force_claim_has_no_blocks():
    r, codes = _codes(_motor())
    assert r.ok is True
    assert r.blocks() == []


def test_unknown_policy_blocks():
    r, codes = _codes(_motor(policy="ZZZ-000"))
    assert "policy_not_found" in codes
    assert r.ok is False


def test_missing_policy_number_blocks():
    r, codes = _codes(_motor(policy=None))
    assert "policy_number_missing" in codes
    assert r.ok is False


def test_cancelled_policy_is_not_active():
    # MOT-77341 is cancelled; give a loss date inside its period
    r, codes = _codes(_motor(policy="MOT-77341", vehicle="KA05GH2020", loss=date(2026, 3, 1)))
    assert "policy_not_active" in codes


def test_future_loss_date_blocks():
    r, codes = _codes(_motor(loss=date(2027, 1, 1)))
    assert "event_date_in_future" in codes


def test_loss_before_policy_start_blocks():
    r, codes = _codes(_motor(loss=date(2025, 12, 1)))
    assert "event_date_before_policy_start" in codes


def test_late_report_is_flagged_not_blocked():
    # loss in Jan, as_of in July -> > 30 day window
    r, codes = _codes(_motor(loss=date(2026, 1, 2)), as_of=date(2026, 7, 20))
    assert "outside_reporting_window" in codes
    # it's a flag, not a block
    assert "outside_reporting_window" not in [f.code for f in r.blocks()]


def test_vehicle_mismatch_is_flagged():
    r, codes = _codes(_motor(vehicle="MH00ZZ9999"))
    assert "insured_item_mismatch" in codes


def test_duplicate_flagged_when_key_already_registered():
    registry = InMemoryClaimsRegistry()
    registry.register("motor", ("MOT-99887", "2026-07-01", "KA01AB1234"))
    r, codes = _codes(_motor(), registry=registry)
    assert "possible_duplicate" in codes


def test_no_duplicate_when_registry_empty():
    r, codes = _codes(_motor(), registry=InMemoryClaimsRegistry())
    assert "possible_duplicate" not in codes
