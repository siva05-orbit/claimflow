"""Stage 4 validation — deterministic rules only (PLAN.md Stage 4).

`validate_claim` is a pure function over the extracted claim, the line profile, and
the reference data. It NEVER approves or rejects — it returns graded findings for the
officer. Finding severities are read from `validation_rules.json` (officer-tunable),
falling back to the code-level default.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Any

from claimflow.lines.base import LineProfile
from claimflow.interfaces.claims_registry import ClaimsRegistry
from claimflow.models.base_claim import BaseClaim
from claimflow.models.validation import Finding, Severity, ValidationResult
from claimflow.refdata import load_policy_master, load_validation_rules


@lru_cache(maxsize=1)
def get_policy_master() -> dict[str, Any]:
    return load_policy_master()


@lru_cache(maxsize=1)
def get_validation_rules() -> dict[str, Any]:
    return load_validation_rules()


def _parse_date(value: Any) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _field_value(claim: BaseClaim, name: str) -> Any:
    field = getattr(claim, name, None)
    return getattr(field, "value", None)


def validate_claim(
    claim: BaseClaim,
    profile: LineProfile,
    policy_master: dict[str, Any],
    rules: dict[str, Any],
    *,
    as_of: date,
    claims_registry: ClaimsRegistry | None = None,
) -> ValidationResult:
    findings: list[Finding] = []
    severities = rules.get("severity_of_findings", {})

    def add(code: str, default: str, message: str, field: str | None = None) -> None:
        findings.append(Finding(
            code=code, severity=Severity(severities.get(code, default)),
            message=message, field=field,
        ))

    # 1. policy number present + exists
    policy_number = _field_value(claim, "policy_number")
    if not policy_number:
        add("policy_number_missing", "block", "No policy number extracted.", "policy_number")
        return ValidationResult(findings=findings)

    index = {p.get("policy_number"): p for p in policy_master.get("policies", [])}
    policy = index.get(policy_number)
    if policy is None:
        add("policy_not_found", "block", f"Policy {policy_number} not in policy master.", "policy_number")
        return ValidationResult(findings=findings)

    # 2. in-force status
    active = rules.get("in_force", {}).get("accepted_active_statuses", ["in_force"])
    if policy.get("status") not in active:
        add("policy_not_active", "block", f"Policy status is '{policy.get('status')}'.", "policy_number")

    # 3. date sanity + in-force on the event date
    ds = rules.get("date_sanity", {})
    event_date = _parse_date(_field_value(claim, profile.event_date_field))
    period_start = _parse_date(policy.get("period_start"))
    period_end = _parse_date(policy.get("period_end"))
    if event_date is None:
        add("event_date_missing", "flag",
            f"No {profile.event_date_field} extracted; date checks skipped.", profile.event_date_field)
    else:
        if ds.get("event_date_not_in_future", True) and event_date > as_of:
            add("event_date_in_future", "block", f"{profile.event_date_field} is in the future.", profile.event_date_field)
        if period_start and ds.get("event_date_not_before_policy_start", True) and event_date < period_start:
            add("event_date_before_policy_start", "block", f"{profile.event_date_field} is before the policy start.", profile.event_date_field)
        if period_start and period_end and not (period_start <= event_date <= period_end):
            add("policy_not_in_force_on_event_date", "block", "Policy was not in force on the event date.", profile.event_date_field)
        window = ds.get("reporting_window_days")
        if window is not None and (as_of - event_date).days > window:
            add("outside_reporting_window", "flag", f"Reported more than {window} days after the event.", profile.event_date_field)

    # 4. insured-item match (line-specific; motor only for now)
    if profile.insured_item_field:
        claim_item = _field_value(claim, profile.insured_item_field)
        policy_item = policy.get(profile.insured_item_field)
        if claim_item and policy_item and claim_item != policy_item:
            add("insured_item_mismatch", "flag",
                f"{profile.insured_item_field} '{claim_item}' does not match policy '{policy_item}'.",
                profile.insured_item_field)

    # 5. duplicate detection (against the claims registry)
    if claims_registry is not None:
        values = [_field_value(claim, f) for f in profile.duplicate_key]
        if all(v is not None for v in values):
            key = tuple(str(v) for v in values)
            if claims_registry.is_registered(profile.id, key):
                add("possible_duplicate", "flag", "A claim with the same key already exists.")

    return ValidationResult(findings=findings)
