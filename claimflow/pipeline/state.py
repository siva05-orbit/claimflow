"""Shared graph state and intent categories for the ClaimFlow pipeline.

The state accumulates as an email flows through the stages (PLAN.md §5).
Each node returns a *partial* update; most fields overwrite, `notes`
accumulates via a reducer so every stage can append an audit breadcrumb.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any

from typing_extensions import TypedDict

# --- Stage 2 intent categories (PLAN.md Stage 2) ---
INTENT_NEW_CLAIM = "new_claim"
INTENT_FOLLOW_UP = "follow_up"
INTENT_DOCUMENT = "document"
INTENT_QUERY = "query"
INTENT_SPAM = "spam"

INTENT_CATEGORIES = (
    INTENT_NEW_CLAIM,
    INTENT_FOLLOW_UP,
    INTENT_DOCUMENT,
    INTENT_QUERY,
    INTENT_SPAM,
)


class ClaimState(TypedDict, total=False):
    """Pipeline state. `total=False` so nodes can contribute their fields only."""

    # --- input ---
    message_id: str
    thread_id: str

    # --- Stage 0: Ingest ---
    envelope_ref: Any          # immutable archive reference (content hash, object key)
    is_duplicate: bool         # dedupe result; True short-circuits the pipeline

    # --- Stage 1: Decompose ---
    documents: list[Any]       # per-document OCR text + citable region map

    # --- Stage 2: Classify ---
    intent: str                # one of INTENT_CATEGORIES
    intent_confidence: float
    line_of_business: str      # detected line: motor/health/property/life, or "undetermined"
    line_confidence: float
    classification: Any        # the full ClassificationResult (for officer/audit)

    # --- Stage 3: Extract ---
    extracted_claim: Any       # a BaseClaim subclass: fields = value + confidence + citation

    # --- Stage 4: Validate ---
    validation: Any            # in-force / date-sanity / duplicate rule results

    # --- Stage 5: Completeness ---
    completeness: Any          # received vs missing documents against the checklist

    # --- Stage 6: Route + Acknowledge ---
    routing: Any               # department + severity tier
    acknowledgement: Any       # deferred, minimal ack (ref no. + missing docs only)

    # --- Stage 7 (terminal): staging output for the officer ---
    staging_record: Any
    officer_task: Any

    # --- cross-cutting audit trail ---
    notes: Annotated[list[str], operator.add]
