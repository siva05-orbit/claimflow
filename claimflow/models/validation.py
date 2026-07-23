"""Stage 4 validation findings (PLAN.md Stage 4).

Deterministic findings only. A finding is `block` (stops auto-progression, needs an
officer) or `flag` (surfaced for attention). `ValidationResult.ok` means "nothing is
blocking" — it is NOT an approval; the pipeline never approves a claim (PLAN.md §1).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    BLOCK = "block"
    FLAG = "flag"
    INFO = "info"


class Finding(BaseModel):
    code: str
    severity: Severity
    message: str
    field: str | None = None


class ValidationResult(BaseModel):
    findings: list[Finding] = Field(default_factory=list)

    def blocks(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.BLOCK]

    def flags(self) -> list[Finding]:
        return [f for f in self.findings if f.severity is Severity.FLAG]

    @property
    def ok(self) -> bool:
        """True when nothing blocks — NOT an approval."""
        return not self.blocks()
