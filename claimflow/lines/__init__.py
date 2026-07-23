"""Line-of-business registry (PLAN.md multi-line scope).

Single lookup point the pipeline uses to resolve the detected line to its
`LineProfile`. Add a line = add its module + register it here.
"""

from __future__ import annotations

from .base import LineProfile
from .health import HEALTH
from .life import LIFE
from .motor import MOTOR
from .property import PROPERTY

LINE_REGISTRY: dict[str, LineProfile] = {p.id: p for p in (MOTOR, HEALTH, PROPERTY, LIFE)}

# sentinel used when Stage 2 cannot confidently determine the line
LINE_UNDETERMINED = "undetermined"


def get_profile(line_of_business: str | None) -> LineProfile | None:
    """Return the LineProfile for a detected line, or None if unknown."""
    if not line_of_business:
        return None
    return LINE_REGISTRY.get(line_of_business)


def known_lines() -> tuple[str, ...]:
    return tuple(LINE_REGISTRY)


__all__ = ["LineProfile", "LINE_REGISTRY", "LINE_UNDETERMINED", "get_profile", "known_lines"]
