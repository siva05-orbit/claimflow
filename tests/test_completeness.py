"""Stage 5 completeness assessment tests (PLAN.md Stage 5)."""

from claimflow.adapters.llm_rule_based import RuleBasedLLM
from claimflow.lines.motor import CauseOfLoss, MOTOR, MotorOwnDamageClaim
from claimflow.models.base_claim import Citation, CitedField
from claimflow.models.document import Document, DocumentSource
from claimflow.rules.completeness import assess_completeness

LLM = RuleBasedLLM()


def _cf(value):
    return CitedField(value=value, confidence=0.99, citation=Citation(document_id="body"))


def _attach(filename, text=""):
    return Document(document_id=filename, source=DocumentSource.ATTACHMENT,
                    mime_type="application/pdf", text=text, filename=filename)


def _assess(documents, claim):
    return assess_completeness(documents, MOTOR.checklist, claim, LLM)


def test_no_documents_all_required_missing():
    result = _assess([], MotorOwnDamageClaim())
    for doc_id in ("claim_form", "policy_copy", "rc_book", "driving_licence",
                   "repair_estimate", "damage_photos", "kyc_id"):
        assert doc_id in result.missing_required


def test_received_document_is_not_missing():
    result = _assess([_attach("rc_book.pdf", "registration certificate")], MotorOwnDamageClaim())
    assert "rc_book" in result.received
    assert "rc_book" not in result.missing_required


def test_conditional_required_when_condition_true():
    claim = MotorOwnDamageClaim(third_party_involved=_cf(True))
    result = _assess([], claim)
    assert "fir" in result.missing_required          # third party -> FIR required


def test_conditional_not_required_when_condition_false():
    claim = MotorOwnDamageClaim(
        third_party_involved=_cf(False),
        cause_of_loss=_cf(CauseOfLoss.COLLISION),
        vehicle_drivable=_cf(True),
    )
    result = _assess([], claim)
    assert "fir" not in result.missing_required
    assert "fire_brigade_report" not in result.missing_required
    assert "spot_survey_consent" not in result.missing_required


def test_conditional_unknown_is_conservatively_required_and_flagged():
    # bare claim -> condition fields absent -> unknown -> required + note
    result = _assess([], MotorOwnDamageClaim())
    assert "fir" in result.missing_required
    fir_item = next(i for i in result.items if i.doc_id == "fir")
    assert fir_item.note is not None and "conservative" in fir_item.note


def test_before_settlement_and_optional_not_required_at_intake():
    result = _assess([], MotorOwnDamageClaim())
    assert "final_repair_invoice" not in result.missing_required  # required_before_settlement
    assert "bank_details" not in result.missing_required          # optional


def test_unclassified_count_tracks_unknown_attachments():
    result = _assess([_attach("mystery.bin", "zzz")], MotorOwnDamageClaim())
    assert result.unclassified_count == 1
