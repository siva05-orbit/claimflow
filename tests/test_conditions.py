"""Structured condition evaluator tests (PLAN.md Stage 5)."""

from datetime import date

from claimflow.lines.motor import CauseOfLoss, MotorOwnDamageClaim
from claimflow.models.base_claim import Citation, CitedField
from claimflow.rules.conditions import evaluate_condition


def _cf(value):
    return CitedField(value=value, confidence=0.99, citation=Citation(document_id="body"))


def test_eq_true_false():
    claim = MotorOwnDamageClaim(third_party_involved=_cf(True))
    assert evaluate_condition({"field": "third_party_involved", "op": "eq", "value": True}, claim) is True
    assert evaluate_condition({"field": "third_party_involved", "op": "eq", "value": False}, claim) is False


def test_in_on_enum_value():
    claim = MotorOwnDamageClaim(cause_of_loss=_cf(CauseOfLoss.THEFT_PARTIAL))
    cond = {"field": "cause_of_loss", "op": "in", "value": ["theft_partial", "vandalism"]}
    assert evaluate_condition(cond, claim) is True


def test_missing_field_is_unknown():
    claim = MotorOwnDamageClaim()  # third_party_involved not extracted
    assert evaluate_condition({"field": "third_party_involved", "op": "eq", "value": True}, claim) is None


def test_present_absent():
    claim = MotorOwnDamageClaim(loss_date=_cf(date(2026, 7, 1)))
    assert evaluate_condition({"field": "loss_date", "op": "present"}, claim) is True
    assert evaluate_condition({"field": "loss_time", "op": "absent"}, claim) is True


def test_any_all_not():
    claim = MotorOwnDamageClaim(third_party_involved=_cf(False),
                                cause_of_loss=_cf(CauseOfLoss.COLLISION))
    any_cond = {"any": [
        {"field": "third_party_involved", "op": "eq", "value": True},
        {"field": "cause_of_loss", "op": "in", "value": ["theft_partial"]},
    ]}
    assert evaluate_condition(any_cond, claim) is False
    assert evaluate_condition({"not": {"field": "third_party_involved", "op": "eq", "value": True}}, claim) is True


def test_free_text_or_unknown_shape_returns_none():
    assert evaluate_condition("third_party_involved == true", MotorOwnDamageClaim()) is None


# --- Stage 6 additions: numeric ops + dict-facts source ------------------
def test_numeric_ops_on_claim():
    from decimal import Decimal
    claim = MotorOwnDamageClaim(estimated_repair_cost=_cf(Decimal("250000")))
    assert evaluate_condition({"field": "estimated_repair_cost", "op": "gt", "value": 200000}, claim) is True
    assert evaluate_condition({"field": "estimated_repair_cost", "op": "le", "value": 200000}, claim) is False


def test_dict_facts_source_eq_and_presence():
    facts = {"claim_type": "cashless", "possible_duplicate": True, "loss_time": None}
    assert evaluate_condition({"field": "claim_type", "op": "eq", "value": "cashless"}, facts) is True
    assert evaluate_condition({"field": "possible_duplicate", "op": "eq", "value": True}, facts) is True
    assert evaluate_condition({"field": "loss_time", "op": "present"}, facts) is False   # None -> absent
    assert evaluate_condition({"field": "missing_key", "op": "absent"}, facts) is True


def test_dict_facts_numeric_and_unknown():
    facts = {"total_billed_amount": 600000}
    assert evaluate_condition({"field": "total_billed_amount", "op": "gt", "value": 500000}, facts) is True
    # comparing a field absent from the facts -> unknown
    assert evaluate_condition({"field": "estimated_loss_amount", "op": "gt", "value": 1}, facts) is None


def test_non_numeric_operand_is_unknown_not_crash():
    facts = {"claim_type": "cashless"}
    assert evaluate_condition({"field": "claim_type", "op": "gt", "value": 100}, facts) is None
