"""Layer-2 citation gate tests (PLAN.md Stage 3 §3 rule 2)."""

from claimflow.citations import resolve_citations
from claimflow.lines.motor import MotorOwnDamageClaim
from claimflow.models.base_claim import Citation, CitedField
from claimflow.models.document import Document, DocumentSource, Region


def _doc():
    return Document(
        document_id="body", source=DocumentSource.BODY, mime_type="text/plain",
        text="Policy MOT-99887", regions=[Region(region_id="b1", text="Policy MOT-99887")],
    )


def _claim_citing(document_id, region_id):
    return MotorOwnDamageClaim(
        policy_number=CitedField[str](
            value="MOT-99887", confidence=0.9,
            citation=Citation(document_id=document_id, region_id=region_id),
        )
    )


def test_field_with_real_document_and_region_is_kept():
    claim, dropped = resolve_citations(_claim_citing("body", "b1"), [_doc()])
    assert dropped == []
    assert claim.policy_number.value == "MOT-99887"


def test_field_citing_unknown_document_is_dropped():
    claim, dropped = resolve_citations(_claim_citing("ghost", "b1"), [_doc()])
    assert "policy_number" in dropped
    assert claim.policy_number.is_missing is True


def test_field_citing_bogus_region_is_dropped():
    claim, dropped = resolve_citations(_claim_citing("body", "b999"), [_doc()])
    assert "policy_number" in dropped
    assert claim.policy_number.value is None


def test_region_id_none_with_valid_document_is_kept():
    claim, dropped = resolve_citations(_claim_citing("body", None), [_doc()])
    assert dropped == []
    assert claim.policy_number.value == "MOT-99887"


def test_missing_field_stays_missing_and_is_not_reported_dropped():
    # a bare claim has no cited values; nothing to drop
    claim, dropped = resolve_citations(MotorOwnDamageClaim(), [_doc()])
    assert dropped == []
    assert claim.policy_number.is_missing is True
