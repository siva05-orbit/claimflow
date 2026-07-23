"""Document-type classification (PLAN.md Stage 5).

Maps each received attachment to a checklist document id, VIA the LLMClient port —
so the dev `RuleBasedLLM` handles it deterministically now and a real LLM/ML classifier
swaps in later with no change here. The email body is not a checklist document and is
skipped.
"""

from __future__ import annotations

from claimflow.interfaces.llm import LLMClient
from claimflow.models.classification import DocumentTypeResult
from claimflow.models.document import Document, DocumentSource
from claimflow.prompts import UNCLASSIFIED, build_doc_type_prompt


def classify_documents(
    documents: list[Document], checklist: dict, llm: LLMClient
) -> tuple[dict[str, list[Document]], list[Document]]:
    """Return ({doc_id: [documents]}, [unclassified documents])."""
    doc_types = [(d["id"], d["name"]) for d in checklist.get("documents", [])]
    valid_ids = {i for i, _ in doc_types}

    received: dict[str, list[Document]] = {}
    unclassified: list[Document] = []
    for doc in documents:
        if doc.source is not DocumentSource.ATTACHMENT:
            continue
        result = llm.complete(build_doc_type_prompt(doc, doc_types), DocumentTypeResult)
        if result.doc_id in valid_ids and result.doc_id != UNCLASSIFIED:
            received.setdefault(result.doc_id, []).append(doc)
        else:
            unclassified.append(doc)
    return received, unclassified
