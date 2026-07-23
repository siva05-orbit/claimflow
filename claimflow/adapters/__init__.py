"""Concrete implementations of claimflow.interfaces.

`dev_deps()` wires the in-memory adapters into a `PipelineDeps` so the graph
runs hermetically on synthetic mail. Real runs build a `PipelineDeps` with
cloud/Gmail/OCR/LLM adapters instead.
"""

from __future__ import annotations

from claimflow.models.envelope import RawMessage

from .claims_memory import InMemoryClaimsRegistry
from .llm_rule_based import RuleBasedLLM
from .mailbox_memory import InMemoryMailbox
from .ocr_plaintext import PlainTextOCR
from .storage_memory import InMemoryStorage

__all__ = [
    "InMemoryMailbox", "InMemoryStorage", "PlainTextOCR", "RuleBasedLLM",
    "InMemoryClaimsRegistry", "dev_deps",
]


def dev_deps(messages: list[RawMessage] | None = None):
    """Build a PipelineDeps backed by deterministic in-memory adapters for
    dev/tests — including the rule-based dev LLM (classify/extract run without a
    real model/API key; the real provider is your call, wired later)."""
    from claimflow.pipeline.deps import PipelineDeps

    return PipelineDeps(
        mailbox=InMemoryMailbox(messages),
        storage=InMemoryStorage(),
        ocr=PlainTextOCR(),
        llm=RuleBasedLLM(),
        claims_registry=InMemoryClaimsRegistry(),
    )
