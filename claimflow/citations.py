"""Layer-2 citation gate (PLAN.md Stage 3 / §3 rule 2).

`CitedField` already drops values with no valid citation at construction (Layer 1).
This adds the node-level check: a surviving citation must point at a *real* Stage 1
artifact — the `document_id` must be a document we actually decomposed, and any
`region_id` must be a real region in that document. Anything that doesn't resolve is
treated as fabricated and dropped to missing.
"""

from __future__ import annotations

from claimflow.models.base_claim import BaseClaim, CitedField
from claimflow.models.document import Document


def resolve_citations(claim: BaseClaim, documents: list[Document]) -> tuple[BaseClaim, list[str]]:
    """Drop any cited field whose citation does not resolve to a real document/region.

    Returns the (mutated) claim and the list of dropped field names.
    """
    doc_ids = {d.document_id for d in documents}
    region_ids = {(d.document_id, r.region_id) for d in documents for r in d.regions}

    dropped: list[str] = []
    for name, field in claim._cited_fields().items():
        if field.is_missing or field.value is None:
            continue
        cit = field.citation
        ok = cit is not None and cit.document_id in doc_ids
        if ok and cit.region_id is not None:
            ok = (cit.document_id, cit.region_id) in region_ids
        if not ok:
            setattr(claim, name, CitedField.missing())
            dropped.append(name)
    return claim, dropped
