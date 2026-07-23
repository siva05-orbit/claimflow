"""Storage: immutable, content-addressed archive for raw inbound email
(WORM). See PLAN.md, Stage 0 — Ingest ("Archive the raw email before
processing") and dedupe on message-id + content hash.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from claimflow.models.envelope import ArchiveRef


class Storage(ABC):
    """Port for archiving raw bytes immutably and looking them up for dedupe."""

    @abstractmethod
    def archive(self, raw_bytes: bytes, metadata: dict[str, Any]) -> ArchiveRef:
        """Store raw_bytes immutably and return a reference (with content hash).

        `metadata` must include "message_id"; "received_at" is used if present.
        """
        ...

    @abstractmethod
    def get(self, ref: ArchiveRef) -> bytes:
        """Retrieve previously archived bytes by reference."""
        ...

    @abstractmethod
    def find(self, message_id: str, content_hash: str) -> ArchiveRef | None:
        """Dedupe lookup: return an existing ref if this message-id OR this
        content hash has already been archived, else None."""
        ...
