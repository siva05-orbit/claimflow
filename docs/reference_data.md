# Reference Data (v1 draft)

> **Status: SYNTHETIC / DRAFT.** None of this is real data. It is the reference
> data the deterministic stages (4–6) load, drafted now so those stages can be
> built and tested on synthetic mail. Every file is a placeholder pending
> officer / compliance / DPO correction and the core-system API confirmation
> (PLAN.md §7, §9). Real policy data only lands after DPO clearance.
>
> Machine-readable files live in `claimflow/reference_data/`; this doc is the
> human-facing description and change log.
>
> Last updated: 2026-07-22

---

## Why these exist, in stage order

The extraction schema (`docs/extraction_schema.md`) covers Stage 3. The
deterministic downstream stages each need reference data that did not exist yet:

Layout: **shared** files at the root, **per-line** files under `lines/<line>/`
(multi-line scope — motor/health/property/life). Loaded via `claimflow/refdata.py`.

| Order | Stage | Reference data | File | Scope |
|---|---|---|---|---|
| 1 | **4 — Validate** | Policy master (does the policy exist / is it in force) | `policy_master.json` | shared |
| 2 | **4 — Validate** | Validation rules (date sanity, finding severity) | `validation_rules.json` | shared |
| 3 | **4 — Validate** | Duplicate-detection **key** | `LineProfile.duplicate_key` (in `claimflow/lines/<line>.py`) | per-line |
| 4 | **5 — Completeness** | Document checklist | `lines/<line>/checklist.json` | per-line |
| 5 | **6 — Route** | Department routing + severity tiers | `lines/<line>/routing_rules.json` | per-line |

Motor is fully specced; health/property/life checklists + routing are **first-pass DRAFT** (`draft-0`).

---

## 1. `policy_master.json` — Stage 4

Synthetic policy records for the in-force / vehicle-match check. Real version is
sourced from the core system's policy API (unconfirmed — PLAN.md §9 item 5).

- Fields: `policy_number`, `insurer`, `product`, `policyholder_name`,
  `vehicle_registration_number`, `make`/`model`/`year_of_manufacture`,
  `period_start`, `period_end`, `status`.
- **`MOT-99887` is kept consistent with the demo email** (`main.py`, vehicle
  `KA01AB1234`) so the demo passes validation.
- The other rows deliberately exercise failure paths: `MOT-55510` (expired),
  `MOT-77341` (cancelled), and different vehicles for mismatch testing.

## 2. `validation_rules.json` — Stage 4

The deterministic checks and their configuration. No model inference (PLAN.md §3
rule 3). Covers: in-force requirements, date sanity (`reporting_window_days: 30`,
no future loss date, not before policy start), the duplicate key
(`policy_number + loss_date + vehicle_registration_number`), and a
`severity_of_findings` map that grades each finding as **block** (stops
auto-progression, needs officer) or **flag** (surfaced for attention). Nothing
here approves or rejects — that stays human. Sum-insured/limit checks are out for
v1 by decision.

## 3. `document_checklist.json` — Stage 5

The motor own-damage checklist Stage 5 diffs received documents against.
**Marked `draft-1`, pending officer correction** (PLAN.md §5). Requirement levels:

- `required` — needed for a usable record; absence => request from claimant.
- `conditional` — required only when its `condition` holds (evaluated against
  extracted `MotorOwnDamageClaim` fields), e.g. FIR when third-party/theft, fire
  brigade report when `cause_of_loss == fire`.
- `required_before_settlement` — not needed at intake, tracked so it is not
  forgotten (final invoice, discharge voucher).
- `optional` — never blocks.

## 4. `routing_rules.json` — Stage 6

Department + severity assignment. Rules evaluate **top-to-bottom, first match
wins**, ending in an unconditional default. Severity tiers are by
`estimated_repair_cost` (low ≤ 50k, medium ≤ 200k, high above), with
`severity_when_cost_unknown: medium`. Special Investigation is routed first (on
possible-duplicate/fraud flags). Deterministic only; output is a staging
assignment for a human, never an approval/price/reserve.

---

## Consistency notes

- Enums (`cause_of_loss`) and field names match `docs/extraction_schema.md` §3.
- Context is Indian private motor own-damage (RC book, FIR, INR, `KA01AB1234`
  registration format), matching the extraction schema's assumptions.
- These files are data, not code. Loaders and the rules that consume them are
  built with Stages 4–6 (not yet implemented).

## Still outstanding (not reference data, but blocking real use)

- **DPO submission outline** — before any real mail/policy data (PLAN.md §7).
- **Core-system policy/staging API** confirmation — the real source for the
  policy master and the promotion target (PLAN.md §9 item 5).
- **Eval-set stratification plan + tracker** — `eval/` still empty (PLAN.md §6).

## Change log
- **2026-07-22** — Initial synthetic drafts created for Stages 4–6
  (policy master, validation rules, document checklist, routing rules). All
  pending officer / compliance / DPO correction.
