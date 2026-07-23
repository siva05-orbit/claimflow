"""Stage 6 routing (PLAN.md Stage 6).

Deterministic department + severity assignment from the line's `routing_rules.json`.
Rules are walked top-to-bottom, FIRST MATCH WINS, with an unconditional `default` last.
Conditions are structured JSON evaluated by the shared safe evaluator (never `eval`).

This assigns a work queue and a triage priority. It never approves, prices, or reserves a
claim (PLAN.md §1) — severity is how urgently a human should look, not a money figure.
"""

from __future__ import annotations

from typing import Any

from claimflow.models.base_claim import BaseClaim
from claimflow.models.routing import RoutingDecision
from claimflow.models.validation import ValidationResult
from claimflow.rules.conditions import evaluate_condition


def _build_facts(claim: BaseClaim | None, validation: ValidationResult | None) -> dict[str, Any]:
    """Flatten claim field values + validation-derived flags into a facts mapping."""
    facts: dict[str, Any] = {}
    if claim is not None:
        for name, field in claim._cited_fields().items():
            val = field.value
            facts[name] = val.value if hasattr(val, "value") else val  # unwrap enums; None if missing
    findings = validation.findings if validation is not None else []
    facts["possible_duplicate"] = any(f.code == "possible_duplicate" for f in findings)
    facts["fraud_flag"] = False  # wired hook; no fraud model in v1 (PLAN.md — future signal)
    return facts


def _severity_by_cost(rules: dict, facts: dict[str, Any]) -> str:
    """Map the line's cost field through `severity_tiers`; unknown -> configured fallback."""
    cost_field = rules.get("cost_field")
    cost = facts.get(cost_field) if cost_field else None
    if cost is None:
        return rules.get("severity_when_cost_unknown", "medium")
    for tier in rules.get("severity_tiers", []):
        ceiling = tier.get("max_cost")
        if ceiling is None or float(cost) <= float(ceiling):
            return tier["tier"]
    return rules.get("severity_when_cost_unknown", "medium")


def _department_name(rules: dict, dept_id: str) -> str:
    for dept in rules.get("departments", []):
        if dept.get("id") == dept_id:
            return dept.get("name", dept_id)
    return dept_id


def _resolve_severity(rule: dict, rules: dict, facts: dict[str, Any]) -> str:
    severity = rule.get("severity", "by_cost")
    return _severity_by_cost(rules, facts) if severity == "by_cost" else severity


def route(
    claim: BaseClaim | None,
    validation: ValidationResult | None,
    routing_rules: dict,
) -> RoutingDecision:
    """First-match-wins over `routing_rules['rules']`; returns a staging assignment."""
    facts = _build_facts(claim, validation)
    reasons: list[str] = []
    if facts["possible_duplicate"]:
        reasons.append("possible_duplicate")

    for idx, rule in enumerate(routing_rules.get("rules", [])):
        if rule.get("default"):
            dept_id = rule["department"]
            return RoutingDecision(
                department_id=dept_id,
                department_name=_department_name(routing_rules, dept_id),
                severity=_resolve_severity(rule, routing_rules, facts),
                matched_rule=idx,
                reasons=reasons + ["default"],
            )
        if evaluate_condition(rule.get("condition"), facts) is True:
            dept_id = rule["department"]
            return RoutingDecision(
                department_id=dept_id,
                department_name=_department_name(routing_rules, dept_id),
                severity=_resolve_severity(rule, routing_rules, facts),
                matched_rule=idx,
                reasons=reasons + [f"matched rule {idx}"],
            )

    # No default rule present (shouldn't happen for well-formed data) — safe fallback.
    return RoutingDecision(
        department_id="unrouted",
        department_name="Unrouted — officer triage",
        severity=routing_rules.get("severity_when_cost_unknown", "medium"),
        matched_rule=-1,
        reasons=reasons + ["no matching rule"],
    )
