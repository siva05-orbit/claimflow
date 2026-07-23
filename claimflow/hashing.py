"""Content hashing helpers. The content hash is the backbone of the audit
trail (PLAN.md §3 rule 5) and of dedupe (PLAN.md Stage 0)."""

from __future__ import annotations

import hashlib


def sha256_hex(data: bytes) -> str:
    """Return the hex SHA-256 digest of `data`."""
    return hashlib.sha256(data).hexdigest()
