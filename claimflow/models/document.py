"""Document + region models — Stage 1 (PLAN.md Stage 1 — Decompose).

A `Region` is the addressable citation anchor: Stage 3 extraction cites a field
back to a `(document_id, region_id)` pair, and the citation rule (PLAN.md §3
rule 2) discards any field whose citation does not resolve to a real region.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class DocumentSource(str, Enum):
    BODY = "body"
    ATTACHMENT = "attachment"


class Region(BaseModel):
    """An individually addressable span of a document — the citation anchor."""

    region_id: str
    text: str
    page: int | None = None                                   # for paginated / scanned docs
    bbox: tuple[float, float, float, float] | None = None     # image/PDF coords; None for text
    char_start: int | None = None                             # offset into the document text
    char_end: int | None = None


class OCRResult(BaseModel):
    """What an OCREngine returns: recognised text plus its region map."""

    text: str = ""
    regions: list[Region] = Field(default_factory=list)


class Document(BaseModel):
    """A normalised unit of a message: the body, or one attachment."""

    document_id: str
    source: DocumentSource
    mime_type: str
    text: str = ""
    regions: list[Region] = Field(default_factory=list)
    filename: str | None = None
    quarantined: bool = False   # reserved: set when a virus scan flags the attachment

    @classmethod
    def from_ocr(
        cls,
        document_id: str,
        ocr: OCRResult,
        *,
        source: DocumentSource,
        mime_type: str,
        filename: str | None = None,
    ) -> "Document":
        return cls(
            document_id=document_id,
            source=source,
            mime_type=mime_type,
            text=ocr.text,
            regions=ocr.regions,
            filename=filename,
        )
