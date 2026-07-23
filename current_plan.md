# Current Plan — active work

> **Stage 6 — Route + Acknowledge — 📝 DESIGN (awaiting sign-off).** See the
> Stage 6 section at the bottom. Stages 0,1,2,3,4,5 ✅ + multi-line framework ✅.
> Stage 5 delivered: `models/completeness.py`, `rules/conditions.py` (structured, safe
> condition evaluator), `rules/doc_classifier.py` (document typing via the LLM port),
> `rules/completeness.py`, `DocumentTypeResult` + dev handling in `RuleBasedLLM`, motor
> checklist conditions converted to structured JSON, real `completeness` node.
> Decisions: LLM-based doc typing (via port; dev fake now, real LLM later) + structured
> conditions. Tests: 75 passing (incl. test_conditions/doc_classifier/completeness).
> Stage 4 delivered: `models/validation.py` (Severity/Finding/ValidationResult),
> `rules/validate.py` (pure `validate_claim`, severities from JSON), `ClaimsRegistry`
> port + `InMemoryClaimsRegistry` (dev duplicate detection), `event_date_field` /
> `insured_item_field` on LineProfile, real `validate` node + staging registers keys.
> Tests: 58 passing (incl. `test_validate.py`).
> Stage 3 delivered: `claimflow/citations.py` (Layer-2 gate), `build_extraction_prompt` +
> `iter_regions_from_prompt` in `prompts.py`, `RuleBasedLLM` dev extraction (policy no. +
> vehicle reg, with real citations), real `extract` node. Tests: 48 passing
> (incl. `test_extract.py`, `test_citations.py`).
> Stage 2 delivered: `models/classification.py`, `prompts.py`, `adapters/llm_rule_based.py`,
> real `classify` node. Real LLM provider/key still your call (flagged).
>
> Delivered: `models/base_claim.py` (shared primitives + `BaseClaim`), `claimflow/lines/`
> (`base.py` LineProfile, `motor/health/property/life.py`, registry), `claimflow/refdata.py`,
> per-line reference data under `reference_data/lines/<line>/`, pipeline threads
> `line_of_business` and resolves a profile in Stages 3–6. Old `models/claim.py` +
> top-level checklist/routing JSON removed. Tests: 29 passing (incl. `test_lines.py`).
>
> Completed so far:
> - Stage 0 Ingest ✅, Stage 1 Decompose ✅ (line-agnostic)
> - Multi-line framework ✅ (this refactor)

---

## 1. Scope change (confirmed 2026-07-22)
- v1 is now **multi-line: motor, health, property, life** (marine/travel out).
- **Line of business (LOB) is a detected dimension.** One pipeline shape; the
  probabilistic + deterministic per-line details are pluggable.
- Approach chosen: **pluggable per-line modules** — Stage 2 detects the LOB, then
  Stages 3/5/6 load a line-specific schema, checklist, and rules.

## 2. Architecture — LOB as a dimension

```
ingest → decompose → classify (intent + LOB)
                        │
             new_claim? ├─ no → handle_non_claim → END
                        └─ yes → extract   ┐
                                 validate  │  all driven by the
                                 completeness  LineProfile for the
                                 route+ack  │  detected LOB
                                 stagin
                                 g    ┘ → END
```
Adding a new line = add a `LineProfile` (schema + reference data). The graph
wiring never changes. Deterministic core stays deterministic (PLAN.md §3 rule 3).

## 3. New building blocks

- **`BaseClaim`** (`claimflow/models/base_claim.py`) — extracted from the current
  `claim.py`: the `CitedField` / `Citation` / `Region` primitives, the citation
  gate, and the per-line machinery (`HIGH_STAKES_FIELDS`, `REQUIRED_FIELDS`,
  thresholds, `missing_required()`, `fields_needing_officer_confirmation()`).
  Each line's schema subclasses it and sets its own high-stakes/required sets.
- **`LineProfile`** (`claimflow/lines/base.py`) — bundles everything line-specific:
  `id`, `display_name`, `schema` (a `BaseClaim` subclass), `checklist`,
  `routing_rules`, `duplicate_key`.
- **`LINE_REGISTRY`** (`claimflow/lines/__init__.py`) — `{lob_id: LineProfile}` plus
  `get_profile(lob) -> LineProfile | None`. Single lookup point for the pipeline.

## 4. File restructure (before → after)

```
models/claim.py                         →  models/base_claim.py   (shared primitives + BaseClaim)
  (MotorOwnDamageClaim part)            →  lines/motor.py         (schema + MOTOR profile)
                                        +  lines/health.py        (HealthClaim + profile)   NEW
                                        +  lines/property.py      (PropertyClaim + profile) NEW
                                        +  lines/life.py          (LifeClaim + profile)     NEW
                                        +  lines/base.py          (LineProfile)             NEW
                                        +  lines/__init__.py      (registry)                NEW

reference_data/document_checklist.json  →  reference_data/lines/motor/checklist.json
reference_data/routing_rules.json       →  reference_data/lines/motor/routing_rules.json
reference_data/policy_master.json       →  stays shared (add health/property/life sample rows)
reference_data/validation_rules.json    →  stays shared for base rules (in-force, date sanity);
                                            per-line duplicate_key moves onto each LineProfile
```
`docs/extraction_schema.md` → generalise intro; keep motor as the first fully-specced
line; add short per-line sections (health/property/life) marked DRAFT.

## 5. Pipeline / state changes

- **`ClaimState`**: add `line_of_business: str` and `line_confidence: float`;
  `extracted_claim` becomes a `BaseClaim` subclass instance.
- **Stage 2 `classify`**: now emits `intent` **and** `line_of_business` (+ confidences).
  The five intent categories are unchanged; LOB is orthogonal. (Dev fake LLM will
  detect both deterministically so the pipeline stays runnable.)
- **`route_after_classify`**: unchanged for intent (only `new_claim` → extract).
  New sub-case: `new_claim` with **unknown/low-confidence LOB** → still creates a
  staging record but flagged `line_undetermined`, skipping the LOB-specific
  extract/validate/completeness (officer picks the line). Exact handling TBD in the
  Stage 2 plan.
- **Stage 3 extract / 4 validate / 5 completeness / 6 route**: each begins with
  `profile = get_profile(state["line_of_business"])` and uses `profile.schema` /
  `profile.checklist` / `profile.duplicate_key` / `profile.routing_rules`.
  Shared validation (policy in-force via `policy_master`, date sanity) stays common.

## 6. Scope of THIS change (incremental — important)

Fully speccing four line schemas is large (health especially — sensitive data,
sub-limits, network hospitals). Proposed staging of the work:

1. **Framework**: `BaseClaim`, `LineProfile`, registry; refactor the four downstream
   node stubs to resolve a profile. (No behaviour change yet — nodes are still stubs.)
2. **Migrate MOTOR fully** into `lines/motor.py` + `reference_data/lines/motor/` (its
   schema + checklist + routing already exist — just move + wire).
3. **Draft HEALTH, PROPERTY, LIFE** as first-pass profiles: a *core* schema (policy,
   claimant, incident/event, a few line-key fields), a DRAFT checklist, and routing.
   Each flagged DRAFT and fleshed out in its own later pass.
4. Update tests to new import paths; add registry + LOB-routing tests.

## 7. Per-line specifics (first-pass)

| Line | Key extra fields (beyond shared policy/claimant) | Duplicate key |
|---|---|---|
| motor | vehicle reg, loss date/desc, damage, driver, FIR | policy + loss_date + vehicle_reg |
| health | patient, hospital, admission/discharge dates, diagnosis, claim type (cashless/reimb.) | policy + admission_date + patient |
| property | risk address, peril, date of loss, damaged items | policy + loss_date + risk_address |
| life | life-assured/deceased, event (death/maturity/rider), event date, nominee | policy + event_type + life_assured |

## 8. Open questions
1. **Health & DPO**: health = sensitive personal data. Does adding it now change the
   DPO submission / access-control approach? (Flag to DPO — noted in PLAN decision log.)
2. **Life claims shape**: death/maturity claims may not be "email intake" in the same
   way as motor. Confirm life is genuinely in the email-intake flow for v1.
3. **Policy master heterogeneity**: keep a common core (policy_number, product,
   holder, period, status) + an optional line-specific block? (proposed: yes)
4. **LOB detection**: part of the same Stage 2 LLM call as intent, or a separate
   deterministic pre-filter + LLM? (decide in the Stage 2 plan)

## 9. Decisions (confirmed via Q&A 2026-07-22)
- Multiple lines of business: **motor, health, property, life**.
- Architecture: **pluggable per-line modules** (not one generic schema).

---

# Stage 2 — Classify — implementation design (for sign-off)

## Goal (PLAN.md Stage 2)
The cost gate. One cheap model call that produces, for each email:
- **intent** — New claim / Follow-up / Document / Query / Spam (only *new claim*
  proceeds to expensive extraction; the ~40% rest branches to `handle_non_claim`).
- **line of business** — motor / health / property / life / undetermined (added by
  the multi-line scope; drives which `LineProfile` Stages 3–6 use).
Low-confidence results are surfaced (flagged), never force-rerouted (PLAN.md Stage 2/6).

## Decision: intent + LOB in ONE call
PLAN calls Stage 2 a single "cheap model call". So intent and LOB are detected in the
**same** `LLMClient.complete(...)` call (one structured output), not two calls or a
separate pre-filter. Cheapest, and keeps the cost gate one hop.

## New model (`claimflow/models/classification.py`)
```python
class Intent(str, Enum):          # values match the existing INTENT_* constants
    NEW_CLAIM="new_claim"; FOLLOW_UP="follow_up"; DOCUMENT="document"; QUERY="query"; SPAM="spam"

class LineOfBusiness(str, Enum):  # values match the registry ids + LINE_UNDETERMINED
    MOTOR="motor"; HEALTH="health"; PROPERTY="property"; LIFE="life"; UNDETERMINED="undetermined"

class ClassificationResult(BaseModel):
    intent: Intent
    intent_confidence: float          # 0..1
    line_of_business: LineOfBusiness
    line_confidence: float            # 0..1
    rationale: str = ""               # short, for the officer/audit trail
```
`state.py` INTENT_* constants stay (their string values equal the enum values), so the
routers keep working unchanged. The node writes the plain string `.value`s into
`state["intent"]` / `state["line_of_business"]` and stores the full result in
`state["classification"]` (new state field) for the officer/audit.

## The LLM call (through the port)
`classify` builds a prompt from the decomposed documents and calls
`self.deps.llm.complete(prompt, ClassificationResult)`. Swapping the dev LLM for a
real one (Anthropic/OpenAI/on-prem) is just changing the adapter — no node change.

**Prompt builder** (`claimflow/pipeline/prompts.py`): `build_classification_prompt(documents)`
assembles instructions + the email/doc text, wrapping the actual content between
explicit delimiters:
```
...instructions (the five intents, the four lines)...
===EMAIL START===
<body + attachment text from Stage 1 documents>
===EMAIL END===
```
The delimiters matter for the dev LLM (below); a real LLM benefits from them too.

## Dev LLM adapter (`claimflow/adapters/llm_rule_based.py`)
`RuleBasedLLM(LLMClient)` — deterministic, no network, so the pipeline stays runnable
and testable (per the "dev defaults, flag when real input needed" working style).
`complete(prompt, response_model)`:
- If `response_model is ClassificationResult`: extract ONLY the text between
  `===EMAIL START===`/`===EMAIL END===` (so instruction words like "motor/health"
  don't cause false matches) and keyword-score it:
  - **LOB**: motor (accident, vehicle, car, RC, registration, garage, repair estimate),
    health (hospital, admission, discharge, diagnosis, patient, surgery), property
    (fire, burglary, flood, premises, house), life (death, deceased, nominee, maturity,
    life assured). Highest score wins; no hits → `undetermined` (low confidence).
  - **intent**: spam markers → spam; question-only / "status of" with no claim detail →
    query; "please find attached"/attachment-only → document; "re:"/"further to"/claim
    no. → follow_up; otherwise, if claim content/LOB present → new_claim.
  - **confidence**: deterministic from match strength (strong keyword ≈ 0.9, weak/default
    ≈ 0.5). Clamped to [0,1].
- Else (e.g. an extraction schema later): return `response_model()` (empty instance).

Wired into `dev_deps()` as `llm=RuleBasedLLM()`.

## Node + routing
- `classify` sets `intent`, `intent_confidence`, `line_of_business`, `line_confidence`,
  `classification`, and an audit note; nothing else changes.
- `route_after_classify` stays **intent-only** (`new_claim` → extract, else
  → handle_non_claim). Low confidence does NOT reroute — it's flagged for Stage 6/officer.
  A `new_claim` with `undetermined` LOB still goes to `extract`, which already skips
  LOB-specific work and flags `line_undetermined`.

## State change
Add `classification: Any` to `ClaimState` (holds the `ClassificationResult`).
`intent` / `line_of_business` scalars already exist.

## Tests (`tests/test_classify.py`)
- RuleBasedLLM: motor/health/property/life content → correct LOB; empty/none → undetermined.
- intent: spam email → spam; a pure question → query; motor claim text → new_claim.
- Instruction words don't leak: a prompt whose instructions mention all lines but whose
  EMAIL body is health-only classifies as health (delimiter isolation works).
- `classify` node populates all four scalars + `classification`, confidences in [0,1].
- Routing: spam → `handle_non_claim`; motor new-claim → `extract`.
- Update `tests/test_pipeline_graph.py::test_new_claim_runs_the_full_extraction_path`
  to use a message with real motor body text (so it classifies as new_claim/motor now
  that classify is real, not a stub).

## Explicit limitations / input-needed
- `RuleBasedLLM` is a dev stand-in; **real LLM provider + API key is your call** (flagged).
- Keyword heuristics are deliberately crude — they exist to make the pipeline runnable and
  to be the swap target for a real model, not to be accurate. Accuracy comes from the real
  LLM + the eval set.

## Open items to confirm
1. OK to add `models/classification.py` (new `Intent`/`LineOfBusiness` enums) rather than
   reusing the loose string constants? (recommended — gives the LLM a constrained schema.)
2. OK that low confidence flags but does not reroute (routing stays intent-only)?

---

# Stage 3 — Extract — implementation design (for sign-off)

## Goal (PLAN.md Stage 3; docs/extraction_schema.md)
The expensive model call. For a `new_claim`, extract the **detected line's** schema
(`profile.schema`) from the decomposed documents. Every field carries value +
confidence + **citation**. Two invariants:
1. **No resolvable citation → no value** (treated as fabricated, dropped to null).
2. **Missing/uncitable → null + flagged, never invented.**
High-stakes fields keep their tighter per-field thresholds + always-confirm rule
(already on the schema via `fields_needing_officer_confirmation()`).

## Two-layer citation gate (the load-bearing part)
- **Layer 1 — model-level (already built).** `CitedField._enforce_citation_gate`
  drops any value whose citation is absent or has an empty `document_id`.
- **Layer 2 — node-level (NEW).** `resolve_citations(claim, documents)` verifies each
  surviving citation points at a *real* Stage 1 artifact: `document_id` must match a
  `Document` in `state["documents"]`; if `region_id` is given it must match a `Region`
  in that document. Anything that doesn't resolve is replaced with `CitedField.missing()`.
  This is the "drop any field whose citation does not resolve to a real region" rule.

## New pieces
- **`claimflow/citations.py`** — `resolve_citations(claim: BaseClaim, documents: list[Document])
  -> tuple[BaseClaim, list[str]]` returns the cleaned claim + the names of dropped fields.
  Line-agnostic (works on any `BaseClaim`). Pure function, unit-tested directly.
- **`build_extraction_prompt(documents, schema)`** in `claimflow/prompts.py` — lists each
  document with its regions (`region_id` + text), and instructs: fill the schema, each
  field `value + confidence + citation{document_id, region_id, snippet}`, `null` if not
  found, never invent. Same `===EMAIL START/END===` delimiter convention.

## Node flow (`extract`)
```
profile = get_profile(state["line_of_business"])
if profile is None:  # undetermined line -> officer picks it; skip extraction
    return {note: "line undetermined, skipped"}
claim = self.deps.llm.complete(build_extraction_prompt(docs, profile.schema), profile.schema)
claim, dropped = resolve_citations(claim, state["documents"])   # Layer 2 gate
return {
  "extracted_claim": claim,
  note: f"{profile.id}: <n> cited, <len(dropped)> dropped, <len(missing_required)> required missing",
}
```
No new state field — `extracted_claim` already exists. Downstream stages call
`claim.missing_required()` (Stage 5 seed) and `claim.fields_needing_officer_confirmation()`.

## Dev LLM (`RuleBasedLLM`) extraction depth
The dev LLM currently returns an **empty** claim for any schema (honest: it can't
extract). Proposed upgrade: a light, best-effort regex for a **few universally useful
fields** — `policy_number` (e.g. `MOT-####`, `HLT-####`, …) and, when the schema has it,
`vehicle_registration_number` (Indian reg pattern) — each set with a **real citation** to
the body document's region. Rationale:
- exercises the Layer-2 citation gate end-to-end (not just in unit tests), and
- gives **Stage 4 validation** an actual `policy_number` to look up in the policy master
  (otherwise every downstream stage has nothing to act on in the demo).
Still crude and clearly a dev stand-in; real extraction is the real LLM's job.

## Tests (`tests/test_extract.py` + `tests/test_citations.py`)
- `resolve_citations`: field citing a real `document_id`(+`region_id`) is kept; citing a
  non-existent `document_id` is dropped to missing; citing a real doc but a bogus
  `region_id` is dropped; a value with no citation stays missing (Layer 1).
- `extract` node: undetermined line → skipped; motor new-claim via dev LLM → returns a
  `MotorOwnDamageClaim`; the dev-extracted `policy_number` is present **and** carries a
  resolvable citation; `missing_required()` reflects the still-empty required fields.
- End-to-end demo: motor email → `policy_number` populated + cited.

## Open items to confirm
1. **Dev-LLM extraction depth** — add the light regex for `policy_number`
   (+ motor `vehicle_registration_number`) with citations [recommended: enables the
   Stage 4 demo + exercises the gate], or keep the dev LLM returning an empty claim?
2. **Citation strictness** — `document_id` must always resolve to a real document; a
   provided `region_id` must resolve to a real region in that document; `region_id`
   `None` is allowed (plain body text with no layout). Confirm.

---

# Stage 4 — Validate — implementation design (for sign-off)

## Goal (PLAN.md Stage 4; validation_rules.json)
Deterministic checks on the extracted claim — **no model inference** (PLAN.md §3 rule 3).
Produces findings graded `block` (stops auto-progression, needs officer) or `flag`
(surfaced for attention). **Never approves or rejects** — just findings for the human.

Checks (v1):
1. **Policy exists** — look up `claim.policy_number` in the policy master.
2. **In-force on the event date** — status active AND event date within the policy period.
3. **Date sanity** — event date not in future, not before policy start, reported within
   `reporting_window_days` (else flag).
4. **Insured-item match** — motor: `vehicle_registration_number` matches the policy
   (other lines deferred — heterogeneous policy master).
5. **Duplicate detection** — same `profile.duplicate_key` already claimed → flag. *(source
   of prior claims is the open decision below.)*

## Small LineProfile additions
Two per-line bits validation needs (the "event date" and "insured item" differ by line):
- `event_date_field: str` — motor/property `loss_date`, health `admission_date`, life `event_date`.
- `insured_item_field: str | None` — motor `vehicle_registration_number`; health/property/life
  `None` for now (their policy-master item matching is line-specific, deferred).

## New model (`claimflow/models/validation.py`)
```python
class Severity(str, Enum): BLOCK="block"; FLAG="flag"; INFO="info"
class Finding(BaseModel): code:str; severity:Severity; message:str; field:str|None=None
class ValidationResult(BaseModel):
    findings: list[Finding] = []
    def blocks(self) -> list[Finding]: ...
    @property
    def ok(self) -> bool: return not self.blocks()   # ok == nothing blocking; NOT "approved"
```

## Validator (`claimflow/rules/validate.py`)
```python
def validate_claim(claim, profile, policy_master, rules, *, as_of: date,
                   claims_registry=None) -> ValidationResult
```
Pure function. Finding **severities are read from** `validation_rules.json`
`severity_of_findings` (officer-tunable), defaulting to `flag`. Loads of the policy
master / rules are cached (module-level). The policy master is **reference data loaded
via `refdata.py` — not a new port** (no infra dependency added).

## `as_of` (the reference "today")
Date checks need a reference date. The node uses `state["envelope_ref"].archived_at`
(the ingest timestamp) so validation is deterministic and tied to when the mail arrived;
tests pass `as_of` explicitly.

## Node flow (`validate`)
```
profile = get_profile(lob); claim = state["extracted_claim"]
if profile is None or claim is None: -> {validation: None, note "skipped"}
result = validate_claim(claim, profile, load_policy_master(), load_validation_rules(),
                        as_of=state["envelope_ref"].archived_at.date(),
                        claims_registry=<per open decision>)
return {"validation": result, note: f"{profile.id}: {n_block} block, {n_flag} flag"}
```

## Tests (`tests/test_validate.py`)
in-force motor claim (MOT-99887 / KA01AB1234, loss in period, within window) → no blocks;
unknown policy → block `policy_not_found`; expired/cancelled policy → block
`policy_not_active`; future loss date → block; loss before policy start → block; late
report → flag `outside_reporting_window`; vehicle mismatch → flag `insured_item_mismatch`;
missing policy_number → block. (Claims built with valid citations so values survive Layer-1.)

## Open decision — duplicate detection source
Duplicate detection needs a record of prior claims, which really lives in the **core
system** (not available yet). Options:
- **(A) Defer** — Stage 4 computes the `duplicate_key` and records it, but flags
  "duplicate history source not wired (core system)". No new dependency. *(Leanest.)*
- **(B) Dev claims registry** — add a tiny in-memory `claims_registry` to `PipelineDeps`
  (like the ingest dedupe index) that records keys of claims reaching staging, so
  re-submitting the same claim in a session actually flags a duplicate. Makes the check
  real/testable now, but adds a dependency.

Per your lean-abstractions preference I'm flagging (B) as a new dependency rather than
adding it by default. Everything else in Stage 4 (checks 1–4) is buildable now regardless.

---

# Stage 5 — Completeness — implementation design (for sign-off)

## Goal (PLAN.md Stage 5)
Diff the received documents against the detected line's checklist. Output a
received/missing list that feeds the acknowledgement (Stage 6) and the officer view.
Deterministic (rules), no model inference for the diff itself.

## The three-step diff
- **A. Required set for THIS claim** — from the line's checklist: `required` always;
  `conditional` only if its condition holds (evaluated against extracted claim fields);
  `required_before_settlement` and `optional` are NOT part of the intake missing list
  (tracked, not blocking).
- **B. Received set** — classify each received `Document` into a checklist doc id
  (which attachment IS the RC book / licence / FIR …). This is the missing link.
- **C. Diff** — `required − received = missing`.

## New piece 1 — document-type classifier (`claimflow/rules/doc_classifier.py`)
`classify_documents(documents, checklist) -> dict[doc_id, list[Document]]`.
Rule-based, deterministic: each checklist entry gains an optional `match_keywords`
list (filename/content hints, officer-editable in the JSON); a `Document` matches a
doc id when a keyword appears in its filename or OCR text. Unmatched documents → an
`unclassified` bucket (surfaced for the officer). This lives in the checklist JSON so
it stays officer-tunable; a real LLM/ML classifier can swap in later (it's a function,
not a port).

## New piece 2 — condition evaluator (`claimflow/rules/conditions.py`)
The checklist's conditional entries move from free-text strings to a **structured,
safe** format (NEVER `eval`):
```json
{"id":"fir","requirement":"conditional",
 "condition":{"any":[
   {"field":"third_party_involved","op":"eq","value":true},
   {"field":"cause_of_loss","op":"in","value":["theft_partial","vandalism"]}]}}
```
`evaluate_condition(condition, claim) -> bool | None` supports leaves
(`eq/ne/in/present/absent` on a claim field's value) and combinators (`all/any/not`).
Returns `None` when it can't decide (e.g. the field wasn't extracted). **Conservative
rule:** a conditional doc whose condition is `None`/unknown is treated as **required +
flagged "condition not evaluated"** (over-request rather than silently miss).

## New model (`claimflow/models/completeness.py`)
```python
class ChecklistItemResult(BaseModel):
    doc_id:str; name:str; requirement:str; required:bool; received:bool; note:str|None=None
class CompletenessResult(BaseModel):
    received: list[str]           # checklist doc ids present
    missing_required: list[str]   # required (incl. conditional-true) not received -> ack + officer
    items: list[ChecklistItemResult]
    unclassified_count: int       # received attachments matching no checklist id
```

## Assessment (`claimflow/rules/completeness.py`)
`assess_completeness(documents, checklist, claim) -> CompletenessResult`:
classify docs → for each checklist entry decide `required_at_intake` (required, or
conditional-with-true/unknown condition) and `received` → build items + missing list.

## Node flow (`completeness`)
```
profile = get_profile(lob); claim = state["extracted_claim"]; docs = state["documents"]
if profile is None: -> skipped
result = assess_completeness(docs, profile.checklist, claim)
return {"completeness": result, note: f"{profile.id}: {len(received)} received, {len(missing_required)} missing"}
```
(`claim` may be `None` on the undetermined path — conditions then evaluate as unknown →
conservative.)

## Reference-data changes
- Add `match_keywords` to each **motor** checklist entry (filename/content hints).
- Convert **motor** conditional entries' `condition` strings → structured form.
- Health/property/life get `match_keywords` + structured conditions **incrementally**
  (their checklists are DRAFT); until then their conditionals evaluate as unknown →
  conservatively required + flagged. Motor is the demo/test line.

## Tests
- `test_conditions.py` — eq/ne/in/present/absent, any/all/not, unknown propagation.
- `test_doc_classifier.py` — `rc_book.pdf` → rc_book; a photo → damage_photos; junk → unclassified.
- `test_completeness.py` — bare claim (no docs) → all `required` missing; with RC + licence
  attachments → those received; conditional FIR required when `third_party_involved` true,
  not required when false, required+flagged when the field is absent.

## Open items to confirm
1. **Document typing** — rule-based on checklist `match_keywords` now [recommended: dev,
   deterministic, officer-tunable, swap for LLM later], vs an LLM classifier now?
2. **Conditions** — move to structured JSON conditions (safe, testable), convert motor
   now + others incrementally, unknown → conservatively required+flagged. Confirm.

---

# Stage 6 — Route + Acknowledge — implementation design (for sign-off)

## Goal (PLAN.md Stage 6)
Two deterministic, template-only jobs on the triaged claim — **no model inference**:
1. **Route** — assign a **department** + **severity tier** by the detected line's
   routing rules (first-match-wins), so a human picks the claim off the right queue.
2. **Acknowledge** — prepare a **deferred, minimal** acknowledgement: reference number +
   missing-document list **only**. Never a coverage confirmation, and **not sent on
   receipt** (PLAN.md Stage 6 — sending on receipt hands a fraud-prober a map of which
   documents are checked). Stage 6 *drafts* it; actual send is a later/officer step.

**Overriding constraint (PLAN.md §1):** routing assigns a queue + a *triage priority*.
Severity is NOT a reserve, price, or coverage decision; the ack never states coverage.

## The free-text problem (same as Stage 5 conditions)
The routing JSON still encodes rules as **free-text `if` strings**:
```json
{"if": "cause_of_loss == theft_partial OR vehicle_drivable == false",
 "department": "theft_total_loss_desk", "severity": "high"}
```
Deterministic routing must not `eval` strings. So — exactly like Stage 5 — convert each
rule's `if` to a **structured condition** and reuse the *same* safe evaluator.

## Reuse `evaluate_condition` (extend, don't fork)
Routing conditions reference three kinds of fact:
- **claim fields** — `cause_of_loss`, `vehicle_drivable`, `third_party_involved`,
  `estimated_repair_cost`, `claim_type`, `event_type`, `total_billed_amount`, …
- **validation-derived** — `possible_duplicate` (true iff Stage 4 emitted that finding).
- **future hook** — `fraud_flag` (no fraud model in v1 → always `false`; named so the SIU
  rule already has its wire, and a real signal drops in later with no rule change).

Two small evaluator changes (`claimflow/rules/conditions.py`):
1. **Accept a facts source, not only a `BaseClaim`.** Generalise the leaf resolver so
   `evaluate_condition(condition, source)` also accepts a plain `Mapping[str, Any]`
   ("facts"). For a dict: *present* = key exists and value is not `None`; value is read
   directly (already-unwrapped). `BaseClaim` path is unchanged.
2. **Add numeric leaf ops** `gt`/`ge`/`lt`/`le` (routing has cost thresholds like
   `estimated_repair_cost > 200000`). Non-numeric operands → `None` (unknown), never a crash.
Both are additive; Stage 5 checklist behaviour is untouched (its tests still pass).

Routing then builds a **facts dict** once — every claim `CitedField`'s unwrapped value,
plus `possible_duplicate` and `fraud_flag` — and evaluates rules against it. A rule whose
condition is `None`/unknown (e.g. an unconverted legacy `if` string) simply **does not
match**, so evaluation falls through to the unconditional `default` rule. Safe by design.

## Severity: `by_cost` derivation
Rules give a literal `severity` (`"high"`) or `"by_cost"`. `by_cost` maps the line's
**cost field** through `severity_tiers` (low/medium/high by cost ceiling); missing cost →
`severity_when_cost_unknown`. The cost field differs per line
(motor `estimated_repair_cost`, health `total_billed_amount`, property
`estimated_loss_amount`, life = n/a → uses the unknown fallback), so add **`"cost_field"`**
to each `routing_rules.json` (officer-tunable, no `LineProfile` change).

## New model (`claimflow/models/routing.py`)
```python
class RoutingDecision(BaseModel):
    department_id: str
    department_name: str
    severity: str                 # low | medium | high
    matched_rule: int             # index of the first matching rule (audit)
    reasons: list[str] = []       # human-readable why (e.g. "possible_duplicate")

class Acknowledgement(BaseModel):
    reference_number: str
    line_of_business: str
    missing_documents: list[str]  # from Stage 5 completeness.missing_required
    body_text: str                # rendered template — ref no. + missing docs ONLY
    sent: bool = False            # DEFERRED: prepared now, not sent on receipt
```

## Reference number (deterministic, no counter)
`reference_number = f"CF-{LINE}-{content_hash[:8]}"` derived from the Stage 0 archive's
content hash (on `envelope_ref`). Deterministic → the same email always yields the same
ref (idempotent re-runs), and needs no external sequence/DB.

## New pieces
- **`claimflow/rules/route.py`** — `route(claim, validation, routing_rules) -> RoutingDecision`.
  Pure. Builds the facts dict, walks `rules` top-to-bottom (first match wins), resolves
  `by_cost` via `severity_tiers`, returns the decision. Department name looked up from the
  `departments` table by id.
- **`claimflow/rules/acknowledge.py`** — `build_acknowledgement(reference_number, line,
  completeness) -> Acknowledgement`. Renders the minimal template from the missing-docs
  list. **Guardrails baked in:** no coverage/approval language, no per-document *status*
  (only the missing list), `sent=False`.

## Node flow (`route_acknowledge`) — replaces the current stub
```
profile = get_profile(lob)
if profile is None:                      # undetermined line
    -> route to a generic "unclassified triage" queue, severity=unknown-fallback;
       ack still drafted with ref no. + (empty/unknown) missing list; note it.
decision = route(claim, validation, profile.routing_rules)
ref = f"CF-{profile.id}-{content_hash[:8]}"     # from envelope_ref
ack = build_acknowledgement(ref, profile.id, completeness)
return {"routing": decision, "acknowledgement": ack, note:
        f"{profile.id}: -> {decision.department_id} ({decision.severity}); ref {ref}, {n_missing} docs pending"}
```
Reads `state["extracted_claim"]`, `state["validation"]`, `state["completeness"]`,
`state["envelope_ref"]`. No new state fields (`routing`, `acknowledgement` already exist).

## Reference-data change
Convert `rules[].if` → structured `condition` and add `cost_field` in **all four**
`routing_rules.json` (each is only 3–5 rules — small, and it makes every line route
correctly, unlike Stage 5 where only motor was converted). Departments/thresholds stay
DRAFT (officer/ops confirm). The `_meta.evaluation` note stays accurate (first-match-wins).

## Tests (`tests/test_route.py`, `tests/test_acknowledge.py`, extend `test_conditions.py`)
- **conditions**: `gt/ge/lt/le` numeric ops; dict-facts source present/absent + compare.
- **route** (motor): plain collision, drivable, cheap → `motor_od_general`/`low`;
  `estimated_repair_cost=250000` → `major_loss_desk`/`high`; `third_party_involved=true`
  → `third_party_desk`, severity `by_cost`; `cause_of_loss=theft_partial` →
  `theft_total_loss_desk`/`high`; validation with a `possible_duplicate` finding →
  `special_investigation`/`high` (first-match-wins beats the theft rule); unknown cost →
  `severity_when_cost_unknown`.
- **acknowledge**: body contains the reference number + each missing doc; contains **no**
  coverage/approval wording; `sent is False`; empty missing list → "no documents pending"
  style line, still no coverage claim.
- **node**: `route_acknowledge` populates `routing` + `acknowledgement`; undetermined line
  → unclassified-triage queue + drafted ack (not crash).
- Update the demo (`main.py`) to print the routed department/severity + the drafted ack.

## Open items to confirm
1. **Reuse + extend `evaluate_condition`** (add dict-facts source + `gt/ge/lt/le`) vs a
   separate routing evaluator? [recommended: reuse — one audited safe evaluator, no `eval`].
2. **Convert all four routing files now** (they're tiny) vs motor-only + others later?
   [recommended: all four — every line routes correctly; departments stay DRAFT].
3. **Reference-number scheme** `CF-<line>-<8 hex of content hash>` (deterministic, no
   counter) — OK, or do you want a sequential/external claim-ref format?
4. **`fraud_flag`** stays a wired-but-always-false hook in v1 (no fraud model); SIU rule
   fires on `possible_duplicate` only for now. Confirm that's the intended v1 behaviour.
