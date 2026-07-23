"""Stage 2 (Classify) tests: intent + line-of-business detection, delimiter
isolation, and routing (PLAN.md Stage 2)."""

from claimflow.adapters import dev_deps
from claimflow.adapters.llm_rule_based import RuleBasedLLM
from claimflow.models.classification import ClassificationResult, Intent, LineOfBusiness
from claimflow.models.document import Document, DocumentSource
from claimflow.models.envelope import RawMessage
from claimflow.pipeline.nodes import PipelineNodes
from claimflow.prompts import build_classification_prompt


def _classify_text(text: str) -> ClassificationResult:
    prompt = build_classification_prompt([Document(document_id="body", source=DocumentSource.BODY,
                                                   mime_type="text/plain", text=text)])
    return RuleBasedLLM().complete(prompt, ClassificationResult)


def test_line_detection_per_line():
    assert _classify_text("My vehicle had an accident, repair estimate attached").line_of_business == LineOfBusiness.MOTOR
    assert _classify_text("Patient was admitted to hospital, diagnosis pending, cashless").line_of_business == LineOfBusiness.HEALTH
    assert _classify_text("A fire damaged the building premises").line_of_business == LineOfBusiness.PROPERTY
    assert _classify_text("The life assured passed away; nominee claim").line_of_business == LineOfBusiness.LIFE


def test_undetermined_when_no_line_keywords():
    r = _classify_text("Hello, I would like some general information please")
    assert r.line_of_business == LineOfBusiness.UNDETERMINED
    assert r.line_confidence == 0.0


def test_intent_new_claim_spam_query():
    assert _classify_text("My vehicle had an accident yesterday").intent == Intent.NEW_CLAIM
    assert _classify_text("Congratulations! lottery winner, click here to unsubscribe").intent == Intent.SPAM
    assert _classify_text("What is the status of my policy renewal?").intent == Intent.QUERY


def test_followup_beats_new_claim():
    r = _classify_text("Further to claim number 123, my vehicle accident update")
    assert r.intent == Intent.FOLLOW_UP


def test_instruction_words_do_not_leak_into_match():
    # the prompt's instructions name every line; the EMAIL body is health-only
    r = _classify_text("Patient admitted to hospital for surgery")
    assert r.line_of_business == LineOfBusiness.HEALTH


def test_confidences_within_bounds():
    r = _classify_text("My vehicle had an accident, motor own damage")
    assert 0.0 <= r.intent_confidence <= 1.0
    assert 0.0 <= r.line_confidence <= 1.0


def test_classify_node_populates_state():
    msg = RawMessage(message_id="m1", thread_id="t1",
                     body_text="My vehicle had an accident, repair estimate attached")
    nodes = PipelineNodes(dev_deps([msg]))
    body = Document(document_id="body", source=DocumentSource.BODY,
                    mime_type="text/plain", text=msg.body_text)
    out = nodes.classify({"documents": [body]})
    assert out["intent"] == "new_claim"
    assert out["line_of_business"] == "motor"
    assert isinstance(out["classification"], ClassificationResult)


def test_routing_uses_intent():
    # spam -> non-claim branch; new_claim -> extract
    assert PipelineNodes.route_after_classify({"intent": "spam"}) == "handle_non_claim"
    assert PipelineNodes.route_after_classify({"intent": "new_claim"}) == "extract"
