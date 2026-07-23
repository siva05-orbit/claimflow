"""Injected dependencies for the pipeline graph.

Nodes never construct providers directly. `build_graph` receives a
`PipelineDeps` and closes the nodes over it, so swapping Gmail -> M365, a
hosted LLM -> on-prem, etc. is a wiring change, not a graph change
(PLAN.md §4 — everything pluggable behind interfaces).

Fields default to None so a bare `build_graph()` compiles for structural
inspection; a real run supplies concrete adapters from claimflow.adapters.
"""

from __future__ import annotations

from dataclasses import dataclass

from claimflow.interfaces.claims_registry import ClaimsRegistry
from claimflow.interfaces.llm import LLMClient
from claimflow.interfaces.mailbox import MailboxConnector
from claimflow.interfaces.ocr import OCREngine
from claimflow.interfaces.storage import Storage


@dataclass
class PipelineDeps:
    mailbox: MailboxConnector | None = None
    storage: Storage | None = None
    ocr: OCREngine | None = None
    llm: LLMClient | None = None
    claims_registry: ClaimsRegistry | None = None
