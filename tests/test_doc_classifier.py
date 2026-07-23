"""Document-type classifier tests (via the dev LLM port) — PLAN.md Stage 5."""

from claimflow.adapters.llm_rule_based import RuleBasedLLM
from claimflow.lines.motor import MOTOR
from claimflow.models.document import Document, DocumentSource
from claimflow.rules.doc_classifier import classify_documents


def _attach(filename, text=""):
    return Document(document_id=filename, source=DocumentSource.ATTACHMENT,
                    mime_type="application/pdf", text=text, filename=filename)


def _body():
    return Document(document_id="body", source=DocumentSource.BODY,
                    mime_type="text/plain", text="my vehicle accident")


def test_rc_book_is_recognised():
    received, unclassified = classify_documents(
        [_attach("rc_book.pdf", "Registration Certificate")], MOTOR.checklist, RuleBasedLLM())
    assert "rc_book" in received
    assert unclassified == []


def test_repair_estimate_is_recognised():
    received, _ = classify_documents(
        [_attach("garage_estimate.pdf", "repair estimate for damage")], MOTOR.checklist, RuleBasedLLM())
    assert "repair_estimate" in received


def test_unrecognised_attachment_is_unclassified():
    received, unclassified = classify_documents(
        [_attach("zzz.bin", "qwerty")], MOTOR.checklist, RuleBasedLLM())
    assert received == {}
    assert len(unclassified) == 1


def test_body_is_not_classified():
    received, unclassified = classify_documents([_body()], MOTOR.checklist, RuleBasedLLM())
    assert received == {}
    assert unclassified == []
