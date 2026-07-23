# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

Early scaffold. The pipeline is orchestrated as a **LangGraph** `StateGraph` whose nodes are the 7 stages below; node bodies are honest stubs (they append an audit note and mark the exact port call to add with a `TODO`). The graph compiles and runs end-to-end today with no providers wired. Read `PLAN.md` before extending it — it is the source of truth for scope, architecture, and constraints, not this file.

## Commands

- Run the graph demo (prints the mermaid graph + runs one email through the skeleton): `uv run main.py`
- Run tests: `uv run pytest -q`
- Run a single test: `uv run pytest tests/test_pipeline_graph.py::test_new_claim_runs_the_full_extraction_path`
- Sync dependencies: `uv sync`
- Add a dependency: `uv add <package>`

No linter/formatter is configured yet. Dependencies so far: `langgraph`, `pydantic`, `python-dotenv` (runtime) and `pytest` (dev). Add provider SDKs (Gmail, OCR, LLM vendor) only when the corresponding adapter is actually built.

## What this project is

ClaimFlow AI is an **intake assistant**: it turns unstructured inbound claim emails into structured, validated, citation-backed claim records and hands them to a human officer for verification. It does clerical work only — read email/thread, handle attachments, detect claim type, extract fields, check documents against a checklist, run deterministic validation, route, and send an acknowledgement.

v1 scope is **multi-line: motor, health, property, life** (marine/travel out). Line of business is a **detected dimension** — Stage 2 detects it, and Stages 3–6 load a line-specific `LineProfile` (schema, checklist, duplicate-key, routing). Motor is fully specced; health/property/life are first-pass DRAFT profiles. Health carries sensitive data (DPO position must be revisited).

## The one constraint that overrides all others

**The AI never approves, rejects, prices, or reserves a claim.** It writes only to a staging record; a human promotes that into the core claims system. There is no code path from model output to the policy admin system without a person in between. This is why compliance can sign off — do not weaken it for a better automation number, and treat any change that blurs this boundary as a design error to flag, not implement.

## Architecture

The pipeline is a LangGraph `StateGraph` (`claimflow/pipeline/`). Key files:
- `state.py` — `ClaimState` (the shared state that accumulates across stages) and the five intent constants. `notes` is the one reducer field (append-only audit trail); everything else overwrites.
- `deps.py` — `PipelineDeps`, a dataclass holding the four injected ports (`mailbox`, `storage`, `ocr`, `llm`). Nodes never construct providers; `build_graph(deps)` closes nodes over them, so swapping providers is a wiring change.
- `nodes.py` — `PipelineNodes`, one method per stage + two router staticmethods (`route_after_ingest`, `route_after_classify`).
- `graph.py` — `build_graph()` wires nodes and the two conditional edges, then `compile()`s. Called with no deps it still compiles (for inspection/tests).

Two conditional edges encode the load-bearing rules: `route_after_ingest` short-circuits duplicates to END (no second claim), and `route_after_classify` sends **only** new claims to the expensive `extract` stage (Stage 2 is the cost gate) — everything else goes to `handle_non_claim`.

**Line of business is pluggable** (`claimflow/lines/`): `base.py` defines `LineProfile` (schema + checklist + duplicate-key + routing); `motor/health/property/life.py` each define a `BaseClaim` subclass + a profile; `__init__.py` is the `LINE_REGISTRY` with `get_profile(lob)`. Shared claim primitives (`CitedField`, `Citation`, the citation gate, `BaseClaim`) live in `models/base_claim.py`. Reference data is JSON: shared `reference_data/{policy_master,validation_rules}.json` + per-line `reference_data/lines/<line>/{checklist,routing_rules}.json`, loaded via `claimflow/refdata.py`. Stages 3–6 begin by resolving `get_profile(state["line_of_business"])`.

It is deterministic-core, probabilistic-edges: the LLM (`llm` port) is called only in the `classify` and `extract` nodes; every other node is ordinary rule-based code. Stages, in order:

0. **Ingest** — Gmail API via a `MailboxConnector` interface; archive raw RFC-822 message + attachments to immutable/WORM cloud object storage with a content hash; dedupe on message-id + content hash.
1. **Decompose** — split body/attachments/thread; type-detect and virus-scan attachments; OCR via self-hosted open-source engine (Tesseract/PaddleOCR — residency-safe); basic thread grouping by Gmail conversation ID (full quoted-reply reconstruction is backlog).
2. **Classify** *(cheap model call)* — intent (New claim / Follow-up / Document / Query / Spam — the cost gate, only new claims proceed) **and** line of business (motor/health/property/life). LOB is orthogonal to intent.
3. **Extract** *(expensive model call)* — schema-constrained extraction against the **detected line's** schema (`profile.schema`). Every field carries value + confidence + citation. Fields without a valid citation are `null` and flagged, never invented. Each line declares its own high-stakes fields with tighter per-field thresholds.
4. **Validate** *(deterministic rules, no LLM)* — policy exists & in-force on the event date; date sanity; duplicate detection using the line's `duplicate_key`. Sum-insured/limit checks are out for v1.
5. **Completeness** *(deterministic rules)* — diff received documents against the **line's** checklist.
6. **Route + Acknowledge** *(rules + template)* — assign department/severity by rule. Acknowledgement is deliberately deferred (not sent on receipt, to avoid handing a fraud-prober an instant map of which documents are checked) and contains only a reference number + missing-document list — never a coverage confirmation.
7. **Officer verification** — UI deferred; the pipeline's terminal output is a structured staging record + officer task with addressable citations and a correction-reason field.

### Design rules that apply to every stage

1. Inbound email is untrusted input — assume incomplete, mistaken, or fraudulent.
2. Every extracted field needs a source citation (document, page, region); no citation means the field is treated as fabricated and discarded.
3. Validation is deterministic code, never model inference.
4. Archive the raw email (with content hash) before any processing — this is the audit trail.
5. Group by thread/conversation, not individual message — key details are often several replies deep.

### Pluggability

Everything is built behind interfaces because key infrastructure decisions are still open: `MailboxConnector`, `Storage`, `OCREngine`, and especially `LLMClient` (model hosting/residency is undecided — swapping hosted ↔ on-prem models must be a config change, not a rewrite).

## Planning documents

- `PLAN.md` — the current working plan (decisions, architecture, sequenced work plan, decision log). Treat as authoritative and update the Decision Log as decisions are made.
- `rough_plan.md` — superseded original context; kept for history, not maintained.
