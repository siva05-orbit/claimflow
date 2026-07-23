"""In-memory ClaimsRegistry for development and tests.

Records claim keys that reach staging so a re-submission of the same claim (a
different email, same policy+date+item) flags as a possible duplicate within a
session. NOT durable — the real registry is backed by the core claims system.
"""

from __future__ import annotations

from claimflow.interfaces.claims_registry import ClaimsRegistry


class InMemoryClaimsRegistry(ClaimsRegistry):
    def __init__(self) -> None:
        self._seen: set[tuple[str, tuple[str, ...]]] = set()

    def is_registered(self, line: str, key: tuple[str, ...]) -> bool:
        return (line, tuple(key)) in self._seen

    def register(self, line: str, key: tuple[str, ...]) -> None:
        self._seen.add((line, tuple(key)))
