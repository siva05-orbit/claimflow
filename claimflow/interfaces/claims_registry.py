"""ClaimsRegistry: a source of already-registered claims, for duplicate detection
(PLAN.md Stage 4).

The real source is the core claims system (not yet available). Behind this port so a
dev in-memory implementation works now and a core-system-backed one swaps in later.
A claim is identified by its line + duplicate-key value tuple (LineProfile.duplicate_key).
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class ClaimsRegistry(ABC):
    @abstractmethod
    def is_registered(self, line: str, key: tuple[str, ...]) -> bool:
        """Has a claim with this (line, key) already been registered?"""
        ...

    @abstractmethod
    def register(self, line: str, key: tuple[str, ...]) -> None:
        """Record that a claim with this (line, key) reached staging."""
        ...
