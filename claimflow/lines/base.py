"""LineProfile — everything the pipeline needs that varies by line of business.

Stages 3–6 resolve a profile from the detected line and read the schema,
checklist, duplicate key, and routing rules off it. Adding a new line is adding
a `LineProfile`; the graph wiring never changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from claimflow.models.base_claim import BaseClaim


@dataclass(frozen=True)
class LineProfile:
    id: str                              # e.g. "motor"
    display_name: str                    # e.g. "Motor own-damage"
    schema: type[BaseClaim]              # the line's extraction schema
    duplicate_key: tuple[str, ...]      # fields that define a duplicate (Stage 4)
    event_date_field: str                # the "event date" field for date checks (Stage 4)
    checklist: dict[str, Any]           # loaded checklist JSON (Stage 5)
    routing_rules: dict[str, Any]       # loaded routing JSON (Stage 6)
    insured_item_field: str | None = None  # field matched against the policy (Stage 4)
