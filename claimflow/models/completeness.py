"""Stage 5 completeness result (PLAN.md Stage 5).

The received/missing diff of documents against the line's checklist. `missing_required`
feeds the acknowledgement (Stage 6) and the officer view. No coverage judgement here.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChecklistItemResult(BaseModel):
    doc_id: str
    name: str
    requirement: str          # required | conditional | required_before_settlement | optional
    required: bool            # required *at intake* for THIS claim
    received: bool
    note: str | None = None   # e.g. "condition not evaluated (conservative)"


class CompletenessResult(BaseModel):
    received: list[str] = Field(default_factory=list)          # checklist doc ids present
    missing_required: list[str] = Field(default_factory=list)  # required-at-intake, not received
    items: list[ChecklistItemResult] = Field(default_factory=list)
    unclassified_count: int = 0                                # attachments matching no checklist id
