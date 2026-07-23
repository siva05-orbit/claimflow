"""Stage 6 acknowledgement tests (PLAN.md Stage 6)."""

from claimflow.models.completeness import CompletenessResult
from claimflow.rules.acknowledge import build_acknowledgement

_BANNED = ("approved", "guarantee", "is covered", "will be paid", "admissible")


def test_reference_number_and_line_present():
    ack = build_acknowledgement("CF-motor-abcd1234", "motor", CompletenessResult())
    assert ack.reference_number == "CF-motor-abcd1234"
    assert ack.reference_number in ack.body_text
    assert "motor" in ack.body_text


def test_missing_documents_are_listed():
    comp = CompletenessResult(missing_required=["rc_book", "driving_licence"])
    ack = build_acknowledgement("CF-motor-abcd1234", "motor", comp)
    assert ack.missing_documents == ["rc_book", "driving_licence"]
    assert "Rc book" in ack.body_text
    assert "Driving licence" in ack.body_text


def test_no_missing_documents_message():
    ack = build_acknowledgement("CF-motor-abcd1234", "motor", CompletenessResult())
    assert ack.missing_documents == []
    assert "no further documents" in ack.body_text.lower()


def test_never_confirms_coverage_and_not_sent():
    comp = CompletenessResult(missing_required=["rc_book"])
    ack = build_acknowledgement("CF-motor-abcd1234", "motor", comp)
    body = ack.body_text.lower()
    for banned in _BANNED:
        assert banned not in body
    assert ack.sent is False


def test_none_completeness_is_safe():
    ack = build_acknowledgement("CF-motor-abcd1234", "motor", None)
    assert ack.missing_documents == []
    assert ack.reference_number in ack.body_text
