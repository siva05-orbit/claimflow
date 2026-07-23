# Motor Own-Damage Extraction Schema (v1 draft)

> **Multi-line note:** the project is now multi-line (motor, health, property, life).
> This document specs the **motor** line — the first fully-specced one. Each line has
> its own schema (`claimflow/lines/<line>.py`), all built on the shared `BaseClaim` /
> `CitedField` machinery (`claimflow/models/base_claim.py`); health/property/life are
> first-pass DRAFT schemas to be specced in their own passes. The Extract stage picks
> the schema from the detected line's `LineProfile`.
>
> **Status: draft for officer correction.** This is the field spec the Extract stage (PLAN.md Stage 3) fills in for every new motor own-damage claim. Field choices, required/optional status, and confidence thresholds below are a sensible starting point — the two design-partner officers should correct them before this freezes. Update the change log at the bottom as edits land.
>
> Context assumed: Indian private motor own-damage (RC book, driving licence, FIR, repair estimate). Adjust if the jurisdiction differs.
>
> Last updated: 2026-07-22

---

## 1. How every field works

This schema does not store bare values. **Every field carries three things** (PLAN.md Stage 3):

- **value** — the extracted content, correctly typed (string, date, number, enum, bool), or `null`.
- **confidence** — the model's self-reported confidence in `[0.0, 1.0]`.
- **citation** — where the value came from: a document, a page, and a region on that page, plus the text snippet.

Two rules govern the payload and are enforced in code, not left to the prompt:

1. **No citation → no value.** A value that does not resolve to a real region in a real document is treated as fabricated and discarded — the field becomes `null` and is flagged missing. This is the primary hallucination control.
2. **Missing → null + flagged, never invented.** If the model cannot find a field, it returns `null` with `is_missing = true`. It never guesses to fill a gap. The Completeness stage (Stage 5) then decides whether to request the missing document.

## 2. High-stakes fields

Four fields are **high-stakes** — a wrong value here has outsized consequences, so they get tighter per-field confidence thresholds and **always require officer confirmation** regardless of confidence:

| Field | Why high-stakes |
|---|---|
| `policy_number` | Wrong value attaches the claim to the wrong policy entirely. |
| `loss_date` | Drives the in-force / coverage-window check; an error can wrongly pass or fail validation. |
| `claimant_name` | Identity matching; wrong name mis-routes and mis-links the claim. |
| `vehicle_registration_number` | Links the incident to the specific insured asset. |

Everything else is standard-stakes. Thresholds are **per field, not global** — see §5.

## 3. Field list

Legend — **Req?**: R = required for a usable claim record, O = optional/enriching. **HS**: ★ = high-stakes.

### 3.1 Policy identification
| Field | Type | Req? | HS | Notes |
|---|---|---|---|---|
| `policy_number` | string | R | ★ | Normalise whitespace/case; do not correct characters. |
| `insurer_name` | string | O | | Named insurer if stated. |
| `policy_period_start` | date | O | | Feeds the in-force check (Stage 4). |
| `policy_period_end` | date | O | | Feeds the in-force check (Stage 4). |

### 3.2 Claimant / insured
| Field | Type | Req? | HS | Notes |
|---|---|---|---|---|
| `claimant_name` | string | R | ★ | The person submitting / on whose behalf the claim is made. |
| `policyholder_name` | string | O | | May differ from claimant (e.g. spouse, company). |
| `relationship_to_policyholder` | string | O | | e.g. self, spouse, driver, company representative. |
| `contact_phone` | string | R | | Primary callback number; keep as written, don't reformat. |
| `contact_email` | string | O | | |

### 3.3 Vehicle
| Field | Type | Req? | HS | Notes |
|---|---|---|---|---|
| `vehicle_registration_number` | string | R | ★ | e.g. `KA01AB1234`. Normalise spacing only. |
| `make` | string | O | | e.g. Maruti, Hyundai. |
| `model` | string | O | | e.g. Swift, i20. |
| `year_of_manufacture` | integer | O | | 4-digit year; sanity-checked in Stage 4. |
| `engine_number` | string | O | | From RC book if present. |
| `chassis_number` | string | O | | VIN / chassis from RC book if present. |

### 3.4 Incident / loss
| Field | Type | Req? | HS | Notes |
|---|---|---|---|---|
| `loss_date` | date | R | ★ | Date of the incident, not the date of email. |
| `loss_time` | time | O | | If stated. |
| `loss_location` | string | R | | Free text as described; no geocoding at extraction. |
| `loss_description` | string | R | | Claimant's account of what happened, verbatim-ish. |
| `cause_of_loss` | enum | O | | One of: `collision`, `theft_partial`, `fire`, `vandalism`, `natural_event`, `falling_object`, `other`. |
| `third_party_involved` | boolean | O | | True if another vehicle/person/property was involved. |

### 3.5 Damage
| Field | Type | Req? | HS | Notes |
|---|---|---|---|---|
| `damage_description` | string | O | | Which parts / extent, as described. |
| `vehicle_drivable` | boolean | O | | Affects towing / garage routing. |
| `estimated_repair_cost` | decimal | O | | From a repair estimate if attached; currency INR assumed. |
| `preferred_garage` | string | O | | Network / cashless preference if stated. |

### 3.6 Driver at time of loss
| Field | Type | Req? | HS | Notes |
|---|---|---|---|---|
| `driver_name` | string | O | | May differ from claimant. |
| `driving_licence_number` | string | O | | From licence document if attached. |

### 3.7 Police / legal
| Field | Type | Req? | HS | Notes |
|---|---|---|---|---|
| `fir_filed` | boolean | O | | Whether a First Information Report was filed. |
| `fir_number` | string | O | | If an FIR is referenced/attached. |
| `police_station` | string | O | | Station of jurisdiction if stated. |

## 4. Citation model

A citation must be resolvable, or the value is dropped:

- `document_id` — which decomposed document/attachment the value came from (email body counts as a document).
- `page` — 1-based page number within that document (`null` for single-page/body text).
- `region` — bounding box on the page (`x, y, width, height`, normalised 0–1), produced by the OCR region map (Stage 1). May be `null` for plain email body text where no layout exists, but `document_id` is always required.
- `snippet` — the source text the value was read from, for quick officer verification.

If `document_id` cannot be filled, the citation is invalid → the value is discarded.

## 5. Confidence thresholds (per field — draft values)

Thresholds are **starting points for officers to tune** against the eval set, not final.

- **High-stakes fields** (`policy_number`, `loss_date`, `claimant_name`, `vehicle_registration_number`): threshold **0.95**, **and** always surfaced for officer confirmation even above it.
- **Standard required fields**: threshold **0.80** — below this, flag for officer attention.
- **Optional fields**: threshold **0.70** — below this, treat as not reliably extracted (null + flagged) rather than guessed.

A field below its threshold is **not discarded** if it still has a valid citation; it is **flagged low-confidence** so the officer looks at it. A field with no valid citation is always discarded regardless of confidence.

## 6. What this schema deliberately does NOT do

- **No coverage or eligibility judgement.** Whether the policy covers this loss is not a field here — that is human assessment, never extracted or inferred.
- **No validation.** In-force checks, date sanity, and duplicate detection are Stage 4 deterministic rules, not part of extraction.
- **No value/quantum decision.** `estimated_repair_cost` is transcribed from a document if present; the model never estimates or adjusts a figure.

## 7. Open questions for officers
- Is `contact_phone` truly always required, or should `contact_email` satisfy the "reachable" requirement instead?
- Should `cause_of_loss` enum values be expanded (e.g. flood vs. other natural events split out)?
- Are engine/chassis numbers worth extracting at intake, or only confirmed later from the RC book by the officer?
- Confirm the four high-stakes fields are the right four for this book of business.

## Change log
- **2026-07-22** — Initial draft created (Phase A item 1). Field list, high-stakes set (policy no., loss date, claimant name, vehicle reg), citation model, and draft per-field thresholds. Pending officer correction.
