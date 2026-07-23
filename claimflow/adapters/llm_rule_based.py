"""Deterministic rule-based LLM adapter for development and tests.

A stand-in for a real `LLMClient` so the pipeline runs and is testable with no
network or API key. It keyword-scores the email content to produce a plausible
`ClassificationResult`. It is DELIBERATELY crude — its job is to make the graph
runnable and to be the swap target for a real model (Anthropic / OpenAI /
on-prem). Real classification accuracy comes from the real LLM + the eval set.
"""

from __future__ import annotations

import re
from typing import TypeVar

from pydantic import BaseModel

from claimflow.interfaces.llm import LLMClient
from claimflow.models.base_claim import BaseClaim, Citation, CitedField
from claimflow.models.classification import (
    ClassificationResult, DocumentTypeResult, Intent, LineOfBusiness,
)
from claimflow.prompts import (
    UNCLASSIFIED, extract_email_content, iter_doc_types_from_prompt, iter_regions_from_prompt,
)

R = TypeVar("R", bound=BaseModel)

# light, best-effort field patterns for the dev extractor (crude on purpose)
_POLICY_RE = re.compile(r"\b[A-Z]{2,4}-\d{3,}\b")
_VEHICLE_RE = re.compile(r"\b[A-Z]{2}\d{1,2}[A-Z]{1,2}\d{3,4}\b")
_STOPWORDS = frozenset({"of", "the", "and", "or", "a", "to", "for", "with", "an"})

_LOB_KEYWORDS: dict[LineOfBusiness, tuple[str, ...]] = {
    LineOfBusiness.MOTOR: (
        "accident", "vehicle", "motor", "rc book", "registration number",
        "garage", "repair estimate", "number plate", "bumper", "own damage",
    ),
    LineOfBusiness.HEALTH: (
        "hospital", "admitted", "admission", "discharge", "diagnosis",
        "patient", "surgery", "cashless", "medical treatment", "icu",
    ),
    LineOfBusiness.PROPERTY: (
        "fire", "burglary", "flood", "premises", "building", "house was",
        "property damage", "earthquake", "storm damage", "break-in",
    ),
    LineOfBusiness.LIFE: (
        "deceased", "nominee", "maturity", "life assured", "passed away",
        "demise", "death claim",
    ),
}

_SPAM_MARKERS = ("unsubscribe", "lottery", "winner", "viagra", "free gift", "click here", "crypto")
_FOLLOWUP_MARKERS = ("further to", "as discussed", "following up", "claim number",
                     "claim no", "reference number", "with reference to", "re:")
_DOCUMENT_MARKERS = ("please find attached", "find attached", "sharing the documents",
                     "attached are", "submitting the documents")
_QUERY_MARKERS = ("what is", "how do i", "how can i", "status of", "when will",
                  "could you", "kindly let me know", "?")


class RuleBasedLLM(LLMClient):
    def complete(self, prompt: str, response_model: type[R]) -> R:
        if response_model is ClassificationResult:
            return self._classify(prompt)  # type: ignore[return-value]
        if response_model is DocumentTypeResult:
            return self._classify_document(prompt)  # type: ignore[return-value]
        if isinstance(response_model, type) and issubclass(response_model, BaseClaim):
            return self._extract(prompt, response_model)  # type: ignore[return-value]
        # Unknown schema: empty instance.
        return response_model()

    # --- Stage 5 dev document typing (keyword match vs candidate names) --
    def _classify_document(self, prompt: str) -> DocumentTypeResult:
        content_tokens = {
            t for t in re.split(r"[^a-z0-9]+", extract_email_content(prompt).lower())
            if len(t) >= 2
        }
        best_id, best_score = UNCLASSIFIED, 0
        for doc_id, name in iter_doc_types_from_prompt(prompt):
            tokens = {
                t for t in re.split(r"[^a-z0-9]+", f"{doc_id} {name}".lower())
                if len(t) >= 2 and t not in _STOPWORDS
            }
            score = len(tokens & content_tokens)  # whole-token overlap, not substring
            if score > best_score:
                best_id, best_score = doc_id, score
        conf = min(0.95, 0.5 + 0.15 * best_score) if best_score else 0.0
        return DocumentTypeResult(doc_id=best_id, confidence=conf)

    # --- Stage 3 dev extraction (crude regex + real citations) ----------
    def _extract(self, prompt: str, schema: type[BaseClaim]) -> BaseClaim:
        regions = iter_regions_from_prompt(prompt)
        claim = schema()
        fields = set(schema.model_fields)
        if "policy_number" in fields:
            self._fill(claim, "policy_number", regions, _POLICY_RE)
        if "vehicle_registration_number" in fields:
            self._fill(claim, "vehicle_registration_number", regions, _VEHICLE_RE)
        return claim

    @staticmethod
    def _fill(claim: BaseClaim, field: str, regions: list[tuple[str, str, str]], pattern: re.Pattern) -> None:
        for document_id, region_id, text in regions:
            m = pattern.search(text)
            if m:
                setattr(claim, field, CitedField(
                    value=m.group(0),
                    confidence=0.8,
                    citation=Citation(document_id=document_id, region_id=region_id, snippet=text[:80]),
                ))
                return

    def _classify(self, prompt: str) -> ClassificationResult:
        text = extract_email_content(prompt).lower()
        lob, lob_conf = self._detect_line(text)
        intent, intent_conf = self._detect_intent(text, lob)
        return ClassificationResult(
            intent=intent,
            intent_confidence=intent_conf,
            line_of_business=lob,
            line_confidence=lob_conf,
            rationale="rule-based dev classifier (keyword match)",
        )

    @staticmethod
    def _detect_line(text: str) -> tuple[LineOfBusiness, float]:
        scores = {
            lob: sum(1 for kw in kws if kw in text)
            for lob, kws in _LOB_KEYWORDS.items()
        }
        best = max(scores, key=lambda k: scores[k])
        if scores[best] == 0:
            return LineOfBusiness.UNDETERMINED, 0.0
        return best, min(0.95, 0.5 + 0.15 * scores[best])

    @staticmethod
    def _detect_intent(text: str, lob: LineOfBusiness) -> tuple[Intent, float]:
        has_claim_signal = lob is not LineOfBusiness.UNDETERMINED
        if any(m in text for m in _SPAM_MARKERS):
            return Intent.SPAM, 0.9
        if any(m in text for m in _FOLLOWUP_MARKERS):
            return Intent.FOLLOW_UP, 0.7
        if has_claim_signal:
            # a new claim commonly attaches documents; claim signal wins
            return Intent.NEW_CLAIM, 0.8
        if any(m in text for m in _DOCUMENT_MARKERS):
            return Intent.DOCUMENT, 0.7
        if any(m in text for m in _QUERY_MARKERS):
            return Intent.QUERY, 0.6
        return Intent.QUERY, 0.4   # low-confidence non-claim fallback
