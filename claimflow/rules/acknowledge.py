"""Stage 6 acknowledgement (PLAN.md Stage 6).

Prepares a deliberately minimal acknowledgement: a reference number and the list of
still-missing documents. Guardrails are baked into the template, not left to a caller:

  * NO coverage / admissibility / settlement confirmation — an explicit disclaimer instead;
  * NO per-document status map (only the missing list), so a fraud-prober can't learn which
    documents are checked (PLAN.md Stage 6);
  * `sent=False` — this is drafted at triage, not sent on receipt.
"""

from __future__ import annotations

from claimflow.models.completeness import CompletenessResult
from claimflow.models.routing import Acknowledgement

_DISCLAIMER = (
    "This acknowledgement confirms that we have received your submission. It is not a "
    "confirmation of policy coverage, claim admissibility, or settlement — those are "
    "assessed separately by a claims officer after review."
)


def _humanise(doc_id: str) -> str:
    return doc_id.replace("_", " ").strip().capitalize()


def build_acknowledgement(
    reference_number: str,
    line_of_business: str,
    completeness: CompletenessResult | None,
) -> Acknowledgement:
    missing = list(completeness.missing_required) if completeness is not None else []

    lines = [
        f"We acknowledge receipt of your {line_of_business} insurance claim submission.",
        f"Your reference number is {reference_number}. Please quote it in all future correspondence.",
        "",
    ]
    if missing:
        lines.append("To proceed, the following document(s) are still required:")
        lines.extend(f"  - {_humanise(doc_id)}" for doc_id in missing)
    else:
        lines.append("No further documents are required from you at this stage.")
    lines.extend(["", _DISCLAIMER])

    return Acknowledgement(
        reference_number=reference_number,
        line_of_business=line_of_business,
        missing_documents=missing,
        body_text="\n".join(lines),
        sent=False,
    )
