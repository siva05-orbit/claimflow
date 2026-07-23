"""Passthrough OCR adapter for development and tests.

Handles text-based attachments by decoding and segmenting them into regions.
It does NOT actually OCR images or PDFs — those return an empty result. Swap
for a real Tesseract / PaddleOCR adapter (PLAN.md Stage 1) to read scans and
photos; the eval set's bad-scan stratum is what measures that adapter.
"""

from __future__ import annotations

from claimflow.interfaces.ocr import OCREngine
from claimflow.models.document import OCRResult
from claimflow.segmentation import segment_into_regions


class PlainTextOCR(OCREngine):
    def extract_text(self, document_bytes: bytes, mime_type: str) -> OCRResult:
        if not mime_type.startswith("text/"):
            # Honest limitation: no real OCR here. A real adapter handles binary.
            return OCRResult(text="", regions=[])
        text = document_bytes.decode("utf-8", errors="replace")
        return OCRResult(text=text, regions=segment_into_regions(text))
