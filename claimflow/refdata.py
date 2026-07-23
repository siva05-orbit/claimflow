"""Loader for the JSON reference data under `claimflow/reference_data/`.

Keeps the data (officer-editable JSON) separate from the code that consumes it.
Shared files live at the root; per-line files live under `lines/<line>/`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).parent / "reference_data"


def load_json(*parts: str) -> Any:
    with open(_ROOT.joinpath(*parts), encoding="utf-8") as fh:
        return json.load(fh)


# --- shared -------------------------------------------------------------
def load_policy_master() -> dict[str, Any]:
    return load_json("policy_master.json")


def load_validation_rules() -> dict[str, Any]:
    return load_json("validation_rules.json")


# --- per-line -----------------------------------------------------------
def load_checklist(line: str) -> dict[str, Any]:
    return load_json("lines", line, "checklist.json")


def load_routing_rules(line: str) -> dict[str, Any]:
    return load_json("lines", line, "routing_rules.json")
