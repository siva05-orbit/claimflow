"""Stage 5 completeness assessment (PLAN.md Stage 5).

Diff received documents against the line's checklist. Deterministic apart from the
document-typing step (which goes through the LLM port). Never judges coverage.
"""

from __future__ import annotations

from claimflow.interfaces.llm import LLMClient
from claimflow.models.base_claim import BaseClaim
from claimflow.models.completeness import ChecklistItemResult, CompletenessResult
from claimflow.models.document import Document
from claimflow.rules.conditions import evaluate_condition
from claimflow.rules.doc_classifier import classify_documents


def _required_at_intake(entry: dict, claim: BaseClaim | None) -> tuple[bool, str | None]:
    level = entry.get("requirement")
    if level == "required":
        return True, None
    if level == "conditional":
        result = evaluate_condition(entry.get("condition"), claim)
        if result is True:
            return True, "condition met"
        if result is False:
            return False, None
        return True, "condition not evaluated (conservative)"
    # required_before_settlement, optional -> not needed at intake
    return False, None


def assess_completeness(
    documents: list[Document], checklist: dict, claim: BaseClaim | None, llm: LLMClient
) -> CompletenessResult:
    received_map, unclassified = classify_documents(documents, checklist, llm)
    received_ids = set(received_map)

    items: list[ChecklistItemResult] = []
    missing: list[str] = []
    for entry in checklist.get("documents", []):
        required, note = _required_at_intake(entry, claim)
        received = entry["id"] in received_ids
        items.append(ChecklistItemResult(
            doc_id=entry["id"], name=entry["name"], requirement=entry["requirement"],
            required=required, received=received, note=note,
        ))
        if required and not received:
            missing.append(entry["id"])

    return CompletenessResult(
        received=sorted(received_ids),
        missing_required=missing,
        items=items,
        unclassified_count=len(unclassified),
    )
