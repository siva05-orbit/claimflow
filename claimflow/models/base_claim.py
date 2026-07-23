"""Shared claim primitives (PLAN.md Stage 3, Phase A).

Line-agnostic building blocks every line-of-business schema is built from:
the `CitedField` value+confidence+citation wrapper, the citation gate, and the
`BaseClaim` base class that carries the per-line high-stakes / required / threshold
machinery. Each line (motor, health, property, life) subclasses `BaseClaim` and
declares its own fields and field-policy sets.

Two invariants are enforced in code here, not left to the prompt:
  1. No valid citation -> the value is discarded (treated as fabricated).
  2. A missing/uncitable field is `null` + flagged, never invented.
"""

from __future__ import annotations

from typing import ClassVar, Generic, TypeVar

from pydantic import BaseModel, Field, field_validator, model_validator

T = TypeVar("T")


# --- citation primitives (docs/extraction_schema.md §4) -----------------
class BBox(BaseModel):
    """A bounding box on a page, normalised to 0..1 (from the OCR region map)."""

    x: float
    y: float
    width: float
    height: float


class Citation(BaseModel):
    """Where an extracted value came from. `document_id` is mandatory; a citation
    without it is invalid and its value gets discarded. `region_id` points into
    the Stage 1 region map when available (Document.regions)."""

    document_id: str
    region_id: str | None = None     # addresses a Stage 1 Region when known
    page: int | None = None          # 1-based; None for body/single-page text
    bbox: BBox | None = None          # None allowed for plain email body text
    snippet: str | None = None       # source text, for quick officer check

    def is_valid(self) -> bool:
        return bool(self.document_id and self.document_id.strip())


class CitedField(BaseModel, Generic[T]):
    """A single extracted field: value + confidence + citation.

    Construct with nothing (`CitedField()`) to represent a missing field. The
    citation gate runs on every instance: a value with no valid citation is
    dropped to None and flagged missing.
    """

    value: T | None = None
    confidence: float = 0.0
    citation: Citation | None = None
    is_missing: bool = True

    @field_validator("confidence")
    @classmethod
    def _clamp_confidence(cls, v: float) -> float:
        return min(1.0, max(0.0, float(v)))

    @model_validator(mode="after")
    def _enforce_citation_gate(self) -> CitedField[T]:
        # Rule 1: no valid citation -> discard the value (treat as fabricated).
        if self.value is not None and (self.citation is None or not self.citation.is_valid()):
            self.value = None
            self.citation = None
            self.confidence = 0.0
        # Rule 2: is_missing is derived, never trusted from input.
        self.is_missing = self.value is None
        return self

    @classmethod
    def missing(cls) -> CitedField[T]:
        """Explicit constructor for a field the model could not extract."""
        return cls()


# --- default thresholds (per-line subclasses may override) --------------
DEFAULT_HIGH_STAKES_THRESHOLD = 0.95
DEFAULT_REQUIRED_THRESHOLD = 0.80
DEFAULT_OPTIONAL_THRESHOLD = 0.70


class BaseClaim(BaseModel):
    """Base for every line-of-business claim schema.

    Subclasses declare their `CitedField` fields and override `HIGH_STAKES_FIELDS`
    / `REQUIRED_FIELDS` (and optionally the thresholds). The helper methods below
    then work uniformly across all lines and feed Completeness (Stage 5) and the
    officer view (Stage 7).
    """

    HIGH_STAKES_FIELDS: ClassVar[frozenset[str]] = frozenset()
    REQUIRED_FIELDS: ClassVar[frozenset[str]] = frozenset()
    HIGH_STAKES_THRESHOLD: ClassVar[float] = DEFAULT_HIGH_STAKES_THRESHOLD
    REQUIRED_THRESHOLD: ClassVar[float] = DEFAULT_REQUIRED_THRESHOLD
    OPTIONAL_THRESHOLD: ClassVar[float] = DEFAULT_OPTIONAL_THRESHOLD

    @classmethod
    def threshold_for(cls, field_name: str) -> float:
        """The confidence threshold below which a field is flagged for review."""
        if field_name in cls.HIGH_STAKES_FIELDS:
            return cls.HIGH_STAKES_THRESHOLD
        if field_name in cls.REQUIRED_FIELDS:
            return cls.REQUIRED_THRESHOLD
        return cls.OPTIONAL_THRESHOLD

    def _cited_fields(self) -> dict[str, CitedField]:
        return {
            name: getattr(self, name)
            for name in type(self).model_fields
            if isinstance(getattr(self, name), CitedField)
        }

    def missing_required(self) -> list[str]:
        """Required fields that came back null/uncitable (feeds Completeness)."""
        fields = self._cited_fields()
        return [name for name in self.REQUIRED_FIELDS if fields[name].is_missing]

    def fields_needing_officer_confirmation(self) -> list[str]:
        """Fields the officer must look at: every present high-stakes field
        (always), plus any present field below its confidence threshold."""
        flagged: list[str] = []
        for name, field in self._cited_fields().items():
            if field.is_missing:
                continue
            if name in self.HIGH_STAKES_FIELDS or field.confidence < self.threshold_for(name):
                flagged.append(name)
        return flagged


# re-exported so schemas can `from ...base_claim import CitedField, Field`
__all__ = ["BBox", "Citation", "CitedField", "BaseClaim", "Field"]
