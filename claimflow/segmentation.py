"""Shared text-to-regions segmentation (PLAN.md Stage 1).

One place that turns plain text into addressable `Region`s, so the body process
and the `PlainTextOCR` attachment adapter produce regions the same way. v1 uses
one region per non-empty line; a later enhancement can segment by paragraph or
by OCR layout block.
"""

from __future__ import annotations

from claimflow.models.document import Region


def segment_into_regions(text: str, *, prefix: str = "r") -> list[Region]:
    """Split `text` into one Region per non-empty line, with char offsets.

    `char_start`/`char_end` index into the original `text` (whitespace-trimmed
    span), so a citation can be resolved back to the exact source characters.
    """
    regions: list[Region] = []
    offset = 0
    index = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped:
            leading = len(line) - len(line.lstrip())
            char_start = offset + leading
            char_end = char_start + len(stripped)
            index += 1
            regions.append(
                Region(
                    region_id=f"{prefix}{index}",
                    text=stripped,
                    char_start=char_start,
                    char_end=char_end,
                )
            )
        offset += len(line)
    return regions
