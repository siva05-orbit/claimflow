"""In-memory Storage adapter for development and tests.

Content-addressed and write-once: the storage key is the content hash, so
identical bytes never overwrite each other. This mimics the WORM / object-lock
semantics PLAN.md Stage 0 requires from the real cloud object store, without
any external infra. NOT durable — swap for a cloud adapter for real runs.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from claimflow.hashing import sha256_hex
from claimflow.interfaces.storage import Storage
from claimflow.models.envelope import ArchiveRef


class InMemoryStorage(Storage):
    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}          # storage_key -> raw bytes
        self._by_message: dict[str, ArchiveRef] = {}  # message_id -> ref
        self._by_hash: dict[str, ArchiveRef] = {}     # content_hash -> ref

    def archive(self, raw_bytes: bytes, metadata: dict[str, Any]) -> ArchiveRef:
        message_id = metadata["message_id"]
        content_hash = sha256_hex(raw_bytes)
        storage_key = f"claims/raw/{content_hash}"

        # write-once: content-addressed, so a re-archive is a no-op on bytes
        self._blobs.setdefault(storage_key, raw_bytes)

        received_at = metadata.get("received_at")
        ref = ArchiveRef(
            content_hash=content_hash,
            storage_key=storage_key,
            message_id=message_id,
            **({"archived_at": received_at} if isinstance(received_at, datetime) else {}),
        )
        self._by_message[message_id] = ref
        self._by_hash[content_hash] = ref
        return ref

    def get(self, ref: ArchiveRef) -> bytes:
        return self._blobs[ref.storage_key]

    def find(self, message_id: str, content_hash: str) -> ArchiveRef | None:
        return self._by_message.get(message_id) or self._by_hash.get(content_hash)
