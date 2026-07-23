"""Email + archive models — Stage 0/1 (PLAN.md Stage 0 — Ingest).

`RawMessage` is untrusted inbound input (PLAN.md §3 rule 1). `ArchiveRef` is
the immutable, content-hashed pointer produced when the raw message is
archived before any processing (PLAN.md §3 rule 5) — everything downstream
points back to it for citations.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Attachment(BaseModel):
    """A single email attachment, as received (not yet scanned or OCR'd)."""

    filename: str
    mime_type: str
    content: bytes


class RawMessage(BaseModel):
    """A message fetched from the mailbox. Untrusted: fields may be missing,
    wrong, or deliberately misleading."""

    message_id: str
    thread_id: str
    received_at: datetime = Field(default_factory=_utcnow)
    sender: str = ""
    subject: str = ""
    body_text: str = ""
    attachments: list[Attachment] = Field(default_factory=list)
    raw_bytes: bytes = b""  # raw RFC-822 message, archived verbatim


class ArchiveRef(BaseModel):
    """Immutable pointer to an archived raw message (Stage 0 output)."""

    content_hash: str            # sha256 hex of raw_bytes
    storage_key: str             # location in the object store
    message_id: str
    archived_at: datetime = Field(default_factory=_utcnow)
