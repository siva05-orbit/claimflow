"""OCREngine: converts an attachment into text with an addressable region map.

See PLAN.md, Stage 1 — Decompose. Every extracted field must cite a
(document, page, region), so OCR output must preserve region addressing. The
email body does NOT go through this port — it is segmented separately; OCR is
reserved for attachments (scanned/image/PDF documents).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from claimflow.models.document import OCRResult


class OCREngine(ABC):
    """Port for turning an attachment's raw bytes into citable text regions."""

    @abstractmethod
    def extract_text(self, document_bytes: bytes, mime_type: str) -> OCRResult:
        """Return recognised text plus a region map (page, bbox) for citations."""
        ...
