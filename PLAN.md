# ClaimFlow AI — Project Plan (v1)

> Supersedes `rough_plan.md` as the working plan. `rough_plan.md` stays as the original context. Update this file as decisions get made; date entries in the Decision Log at the bottom.
>
> Last updated: 2026-07-22

---

## 1. Purpose and the load-bearing constraint

ClaimFlow AI is an **intake assistant**. It turns unstructured inbound claim emails into structured, validated, citation-backed claim records and hands them to a human officer for verification.

It does clerical work only: read the email and thread, handle attachments, detect claim type, extract fields, check documents against a checklist, run deterministic validation, route, and send an acknowledgement.

**It never approves, rejects, prices, or reserves a claim.** The AI writes only to a **staging record**. A human promotes that record into the core system. There is no path from model output to the policy admin system without a person in between. This is the reason compliance can sign off, and it is not relaxed for any automation metric.

---

## 2. Confirmed decisions (this phase)

These were settled in planning and drive everything below.

| Area | Decision |
|---|---|
| **Deliverable for this phase** | Both, **docs first** — build the planning artifacts, then a prototype in the same folder. |
| **Data available** | **Real mailbox access** (Google Workspace / Gmail). Real emails only touch anything after DPO clearance. |
| **Core claims system** | Has a **REST / modern API** — staging records eventually promoted through it by a human. |
| **Model hosting** | **Undecided.** Pipeline is built **model-agnostic** behind an interface; residency decision made before any real mail is processed by a hosted model. |
| **v1 scope** | **Multi-line: motor, health, property, life.** *(Revised 2026-07-22 — was motor-only.)* Line of business is a detected dimension; the pipeline is one shape with **pluggable per-line modules** (schema, checklist, validation duplicate-key, routing). Marine / travel out for now. See `current_plan.md` for the per-line architecture. |
| **Tech stack** | **Python** throughout the pipeline. |

---

## 3. Non-negotiable design rules

Carried into every task. If a decision seems to violate one, stop and flag it.

1. **Inbound email is untrusted input** — incomplete, mistaken, or fraudulent. Everything downstream assumes this.
2. **Every extracted field needs a source citation** (document, page, region). No valid citation → treated as fabricated and discarded. Primary hallucination control.
3. **Validation is deterministic code, not model inference.** Policy checks, date sanity, duplicate detection — rules, no LLM.
4. **The acknowledgement never confirms coverage.** Reference number + missing-document list only.
5. **Archive the raw email before processing** — immutable storage, content hash. Audit trail, first thing a regulator asks for.
6. **Threads, not messages** — group by conversation; the real detail is often deep in a forward.

---

## 4. Architecture principles (from the decisions)

- **Everything pluggable behind interfaces.** Mailbox connector, storage, OCR engine, and the LLM are all swappable. Model hosting is undecided, so nothing hard-codes a provider.
- **Model-agnostic LLM layer.** A single `LLMClient` interface; classify and extract call through it. Swapping hosted ↔ on-prem is a config change, not a rewrite.
- **Deterministic core, probabilistic edges.** The model only classifies and extracts. Validation, completeness, routing, and acknowledgement are ordinary code.
- **Staging-only writes.** The pipeline's terminal output is a staging record + officer task. No write path to the core system exists in the code.

---

## 5. Pipeline modules — v1 specification

Each module's design reflects the answers given in planning.

### Stage 0 — Ingest  *(plumbing)*
- **Source:** Google Workspace / Gmail via the Gmail API. Built behind a `MailboxConnector` interface so a future M365/IMAP swap is contained.
- **Raw archive:** **Cloud object store** with versioning + object lock (WORM) for true immutability. Store the raw RFC-822 message + all attachments; record a **content hash** per object.
- **Dedupe:** on message-id + content hash; a re-delivered or re-forwarded email does not create a second claim.
- **Output:** an immutable archived envelope reference that everything downstream points back to for citations.

### Stage 1 — Decompose  *(plumbing + OCR)*
- Split body / attachments / thread. Type-detect each attachment; virus scan before anything opens it.
- **OCR:** **open-source (Tesseract / PaddleOCR)**, self-hosted — residency-safe, no data leaves premises for OCR. Accepted trade-off: weaker on angled phone photos; the eval set's bad-scan stratum measures this.
- **Threads:** **basic thread grouping for v1** — group by Gmail conversation ID; treat the latest message + its attachments as primary. Full quoted-reply reconstruction is a later enhancement (tracked in backlog).
- **Output:** a normalised, OCR'd, per-document text + region map, each region addressable for citations.

### Stage 2 — Classify intent  *(cheap model call)*
- **Five categories, kept as-is:** New claim / Follow-up / Document / Query / Spam.
- Only ~60% (new claims) proceed to expensive extraction; this stage is the cost gate.
- Low-confidence classifications are surfaced rather than silently forced (routing handled in Stage 6).

### Stage 3 — Extract  *(expensive model call)*
- Schema-constrained extraction against the **motor own-damage schema** (drafted as a foundation artifact).
- **Each field carries: value + model confidence + citation** (document, page, region).
- **Missing / uncitable fields → `null` + flagged missing. Never invented.** The completeness stage then requests the document. No low-confidence guesses written into fields.
- **High-stakes fields** (tighter thresholds, officer must confirm): **policy number, loss date, claimant name, vehicle registration number.** Per-field thresholds, not a global one.

### Stage 4 — Validate  *(deterministic rules)*
v1 checks:
- **Policy exists & in-force** — lookup against policy master, active on the loss date.
- **Date sanity** — loss date not in the future, not before policy start, reported within the allowed window.
- **Duplicate detection** — same policy + loss date + vehicle already claimed → flag as possible duplicate.
- *Out for v1:* sum-insured / limit checks (deferred; revisit once the above are solid).

### Stage 5 — Completeness  *(deterministic rules)*
- Diff received documents against the **motor own-damage checklist**. **We draft a standard checklist now**, then correct it with the design-partner officers.
- Output: a received/missing list that feeds both the acknowledgement and the officer view.

### Stage 6 — Route + Acknowledge  *(rules + template)*
- Assign department + severity tier by rule.
- **Acknowledgement is deferred — sent after basic triage, not on receipt.** This avoids handing a fraud-prober an instant map of which documents we check. Content stays minimal: reference number + missing-document list, never coverage confirmation.

### Stage 7 — Officer verification  *(UI — deferred)*
- **UI shape decided later.** For now the pipeline's terminal output is a **structured staging record + an officer task**, including citations as addressable references and a correction-reason field, so whatever UI we build later has everything it needs.
- Design intent retained: split-view with region highlighting and correction-reason capture, but not built this phase.

---

## 6. Evaluation set

- **Build the stratification plan + tracking spreadsheet now.** Officers label real cases into it over time (post-DPO). Frozen once populated; every prompt tweak / model swap runs against it before production.
- Composition (stratified, not random): clean submissions; genuinely bad scans; multi-language / code-mixed; long forwarded threads; looks-like-a-claim-but-isn't; known-fraudulent / previously-rejected; genuine officer-disagreement cases (this last sets the realistic accuracy ceiling).
- Officer corrections from shadow/assisted mode are the highest-value data; the "source error vs extraction error" flag is what makes them usable.

---

## 7. Data governance

- **DPO submission: outline now.** Skeleton covering lawful basis, pseudonymisation approach (preserve formats so validation logic still exercises), and access controls for the eval set. Filled in with the DPO before any real mailbox export lands anywhere.
- **Hard gate:** no real claim emails are processed, exported, or stored for development until DPO clearance is in place. Real mailbox access exists but stays unused for dev until then.

---

## 8. Baselines & rollout

- **Baseline measurement: deferred** for this phase, but must be captured **before shadow deploy** — flagged here so it is not skipped. (Skipping it is the classic reason these programmes can't be defended at renewal.)
- Rollout stays uncompressed: **Shadow → Assisted → Selective auto-registration.** Shadow is the evidence base for every later approval; auto-registration only for high-accuracy, below-threshold claim types with a random audit sample, auto-reverting to assisted on any deterioration.

---

## 9. Sequenced work plan

### Phase A — Foundation docs (now)
1. Draft the **motor own-damage extraction schema** — field list, types, required/optional, high-stakes flag (policy no., loss date, claimant name, vehicle reg).
2. Draft the **standard motor own-damage document checklist**, marked for officer correction.
3. Build the **eval-set stratification plan + tracking spreadsheet**.
4. **DPO submission outline** — lawful basis, pseudonymisation, access controls.
5. Confirm the **core-system API** surface we'll eventually promote staging records through (endpoints, auth, staging model).

### Phase B — Prototype skeleton (Python)
6. Project scaffold + pluggable interfaces (`MailboxConnector`, `Storage`, `OCREngine`, `LLMClient`).
7. **Ingest**: Gmail polling, cloud object-store archive + hash, dedupe. *(Runs on synthetic/redacted mail until DPO clearance.)*
8. **Decompose**: type detection, virus scan, Tesseract/PaddleOCR, basic thread grouping.
9. **Classify**: five-category intent classifier through `LLMClient`.
10. **Extract**: schema-constrained extraction with confidence + citations; null-on-missing; per-field high-stakes thresholds.
11. **Validate**: policy in-force, date sanity, duplicate detection.
12. **Completeness**: checklist diff.
13. **Route + Acknowledge**: rules + deferred, minimal acknowledgement template.
14. **Staging record + officer task** output (UI deferred).

### Phase C — Evaluation & pilot prep
15. Accuracy harness that runs the frozen corpus and reports field-level accuracy on every change.
16. Baseline measurement plan (before shadow).
17. Shadow-mode comparison reporting — scheduled weekly accuracy summary.

### Cross-cutting / people
- Two senior claims officers as **design partners from the start**.
- Compliance + DPO engaged from inception.
- Internal framing: removes clerical load so officers spend time on assessment — **not** a headcount play.

---

## 10. Open items still to resolve
- Model hosting / residency position (parked; needed before hosted-model use on real mail).
- Core-system staging record schema specifics (needs the API investigation).
- Officer verification UI shape (deferred by decision).
- Handling of the ~40% non-claim volume, especially attaching follow-ups to the right existing claim (harder than new-claim extraction).
- Sum-insured / limit validation (out of v1, revisit).
- Full thread reconstruction beyond basic grouping.

---

## 11. Things that will kill this
- Source data quality, not model quality — scattered checklists/policy data.
- A verification UI officers alt-tab past instead of using.
- Skipping baselines, then being unable to defend the project at renewal.
- Compressing shadow mode because early results looked good.
- Letting "just this once" erode the human-in-the-loop rule.

---

## Decision Log
- **2026-07-22** — **Scope widened from motor-only to multi-line (motor, health, property, life).** Architecture: line of business is detected at Stage 2, then Stages 3/5/6 load a line-specific schema, checklist, and rules via a pluggable `LineProfile` registry; deterministic core unchanged. Reverses the original "motor own-damage only" decision. Note: health introduces sensitive personal data (sub-limits, network-hospital logic) — DPO position must be revisited. Detailed refactor design in `current_plan.md`.
- **2026-07-22** — Initial plan created from `rough_plan.md` + planning Q&A. Confirmed: docs-first then prototype; Gmail ingest; cloud object-store archive; open-source OCR; basic thread grouping; five intent classes; value+confidence+citation extraction with null-on-missing; four high-stakes fields; validation = in-force + date sanity + duplicate; standard checklist to be drafted; deferred acknowledgement; UI deferred; eval stratification + tracker now; baselines deferred (before shadow); Python; DPO outline now; model hosting undecided (model-agnostic build).
