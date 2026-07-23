"""Schema tests (PLAN.md Stage 3 / docs/extraction_schema.md).

The two load-bearing invariants: a value with no valid citation is discarded,
and a bare claim is fully missing. Plus the officer-confirmation policy. These
exercise the shared BaseClaim machinery via the motor line.
"""

from datetime import date

from claimflow.models.base_claim import BBox, Citation, CitedField
from claimflow.lines.motor import MotorOwnDamageClaim


def _cite(doc="body") -> Citation:
    return Citation(document_id=doc, page=1, bbox=BBox(x=0.1, y=0.1, width=0.2, height=0.05), snippet="POL123")


def test_bare_claim_is_fully_missing():
    claim = MotorOwnDamageClaim()
    assert claim.policy_number.is_missing is True
    assert claim.policy_number.value is None
    # every required field is reported missing
    assert set(claim.missing_required()) == {
        "policy_number", "claimant_name", "contact_phone",
        "vehicle_registration_number", "loss_date", "loss_location",
        "loss_description",
    }


def test_value_with_valid_citation_is_kept():
    f = CitedField[str](value="KA01AB1234", confidence=0.97, citation=_cite("rc_book"))
    assert f.value == "KA01AB1234"
    assert f.is_missing is False


def test_value_without_citation_is_discarded():
    # the model returned a value but no citation -> treat as fabricated
    f = CitedField[str](value="MADE-UP", confidence=0.99, citation=None)
    assert f.value is None
    assert f.is_missing is True
    assert f.confidence == 0.0


def test_value_with_invalid_citation_is_discarded():
    f = CitedField[str](value="x", confidence=0.9, citation=Citation(document_id="   "))
    assert f.value is None
    assert f.is_missing is True


def test_confidence_is_clamped():
    assert CitedField[str](value="a", confidence=5.0, citation=_cite()).confidence == 1.0
    assert CitedField[str](value="a", confidence=-1.0, citation=_cite()).confidence == 0.0


def test_high_stakes_always_need_confirmation_even_when_confident():
    claim = MotorOwnDamageClaim(
        policy_number=CitedField[str](value="POL123", confidence=1.0, citation=_cite()),
        loss_date=CitedField[date](value=date(2026, 7, 1), confidence=1.0, citation=_cite()),
    )
    needs = claim.fields_needing_officer_confirmation()
    assert "policy_number" in needs
    assert "loss_date" in needs


def test_low_confidence_standard_field_is_flagged():
    claim = MotorOwnDamageClaim(
        loss_location=CitedField[str](value="MG Road", confidence=0.5, citation=_cite()),
    )
    assert "loss_location" in claim.fields_needing_officer_confirmation()


def test_confident_standard_field_not_flagged():
    claim = MotorOwnDamageClaim(
        loss_location=CitedField[str](value="MG Road", confidence=0.95, citation=_cite()),
    )
    assert "loss_location" not in claim.fields_needing_officer_confirmation()


def test_threshold_policy():
    assert MotorOwnDamageClaim.threshold_for("policy_number") == 0.95   # high-stakes
    assert MotorOwnDamageClaim.threshold_for("loss_location") == 0.80   # required
    assert MotorOwnDamageClaim.threshold_for("make") == 0.70            # optional
    assert MotorOwnDamageClaim.HIGH_STAKES_FIELDS == {
        "policy_number", "loss_date", "claimant_name", "vehicle_registration_number",
    }
