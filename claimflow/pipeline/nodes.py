"""Pipeline stage nodes (PLAN.md §5).

Each method is a LangGraph node: it takes the current `ClaimState` and
returns a *partial* update. Bodies are honest skeletons — they record an
audit note and leave a `TODO` marking the exact port call to add once the
corresponding adapter / prompt / schema exists. The graph is fully wired and
invokable now; stages fill in incrementally.

Design rules carried into every node (PLAN.md §3):
  * inbound email is untrusted input;
  * every extracted field needs a citation or it is discarded;
  * validation is deterministic code, never model inference.
"""

from __future__ import annotations

from datetime import date

from claimflow.citations import resolve_citations
from claimflow.hashing import sha256_hex
from claimflow.lines import LINE_UNDETERMINED, get_profile
from claimflow.models.classification import ClassificationResult
from claimflow.models.document import Document, DocumentSource
from claimflow.models.envelope import RawMessage
from claimflow.models.routing import RoutingDecision
from claimflow.prompts import build_classification_prompt, build_extraction_prompt
from claimflow.rules.acknowledge import build_acknowledgement
from claimflow.rules.completeness import assess_completeness
from claimflow.rules.route import route
from claimflow.rules.validate import get_policy_master, get_validation_rules, validate_claim
from claimflow.segmentation import segment_into_regions

from .deps import PipelineDeps
from .state import (
    INTENT_NEW_CLAIM,
    ClaimState,
)


def _sniff_mime(data: bytes, declared: str) -> str:
    """Detect type from magic bytes; fall back to the declared MIME.

    Inbound email is untrusted (PLAN.md §3 rule 1), so the declared type is a
    hint, not the truth. This covers the common motor-claim attachment types;
    a full libmagic integration is a later enhancement.
    """
    if data[:5] == b"%PDF-":
        return "application/pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    return declared or "application/octet-stream"


class PipelineNodes:
    """Holds injected deps; exposes one method per pipeline stage."""

    def __init__(self, deps: PipelineDeps) -> None:
        self.deps = deps

    # --- Stage 0: Ingest (plumbing) -------------------------------------
    def ingest(self, state: ClaimState) -> dict:
        """Fetch the raw email, dedupe, then archive it immutably.

        PLAN.md Stage 0 — archive the raw message *before* processing; dedupe
        on message-id + content hash so a re-delivered/re-forwarded email never
        opens a second claim. The archived ref is what everything downstream
        cites back to.
        """
        message = self.deps.mailbox.fetch_message(state["message_id"])
        content_hash = sha256_hex(message.raw_bytes)

        existing = self.deps.storage.find(message.message_id, content_hash)
        if existing is not None:
            return {
                "is_duplicate": True,
                "envelope_ref": existing,
                "notes": [f"stage0 ingest: duplicate of {existing.storage_key}"],
            }

        ref = self.deps.storage.archive(
            message.raw_bytes,
            {"message_id": message.message_id, "received_at": message.received_at},
        )
        return {
            "is_duplicate": False,
            "envelope_ref": ref,
            "notes": [f"stage0 ingest: archived {ref.storage_key}"],
        }

    # --- Stage 1: Decompose (plumbing + OCR) ----------------------------
    def decompose(self, state: ClaimState) -> dict:
        """Split the primary message into citable documents.

        PLAN.md Stage 1 — basic thread grouping (latest message = primary);
        body is segmented directly; each attachment is type-sniffed and OCR'd
        into a text + region map. Regions are what Stage 3 citations resolve to.
        """
        primary = self._primary_message(state)
        documents: list[Document] = [self._body_document(primary)]

        for i, att in enumerate(primary.attachments, start=1):
            mime = _sniff_mime(att.content, att.mime_type)
            # TODO: virus-scan att.content BEFORE opening it (no scanner wired yet)
            ocr = self.deps.ocr.extract_text(att.content, mime)
            documents.append(
                Document.from_ocr(
                    document_id=f"att-{i}",
                    ocr=ocr,
                    source=DocumentSource.ATTACHMENT,
                    mime_type=mime,
                    filename=att.filename,
                )
            )

        n_regions = sum(len(d.regions) for d in documents)
        return {
            "documents": documents,
            "notes": [
                f"stage1 decompose: {len(documents)} document(s), {n_regions} region(s)"
            ],
        }

    def _primary_message(self, state: ClaimState) -> RawMessage:
        """Basic thread grouping: the message under processing, or — falling
        back — the latest message in the thread (PLAN.md Stage 1)."""
        thread = self.deps.mailbox.fetch_thread(state["thread_id"])
        for msg in thread:
            if msg.message_id == state.get("message_id"):
                return msg
        return max(thread, key=lambda m: m.received_at)

    @staticmethod
    def _body_document(message: RawMessage) -> Document:
        """The email body as its own document (separate from the OCR path)."""
        return Document(
            document_id="body",
            source=DocumentSource.BODY,
            mime_type="text/plain",
            text=message.body_text,
            regions=segment_into_regions(message.body_text, prefix="b"),
        )

    # --- Stage 2: Classify intent (cheap model call) --------------------
    def classify(self, state: ClaimState) -> dict:
        """Classify intent AND line of business via the LLM port.

        PLAN.md Stage 2 — the cost gate; only new claims proceed to expensive
        extraction. Intent and line of business come from a single structured
        LLM call. Low-confidence results are surfaced (stored + noted), never
        force-rerouted — routing stays intent-only.
        """
        prompt = build_classification_prompt(state.get("documents", []))
        result = self.deps.llm.complete(prompt, ClassificationResult)
        return {
            "intent": result.intent.value,
            "intent_confidence": result.intent_confidence,
            "line_of_business": result.line_of_business.value,
            "line_confidence": result.line_confidence,
            "classification": result,
            "notes": [
                f"stage2 classify: {result.intent.value} / {result.line_of_business.value} "
                f"(conf {result.intent_confidence:.2f}/{result.line_confidence:.2f})"
            ],
        }

    # --- Stage 3: Extract (expensive model call) ------------------------
    def extract(self, state: ClaimState) -> dict:
        """Schema-constrained extraction against the detected line's schema.

        PLAN.md Stage 3 — each field carries value + confidence + citation.
        The LLM fills `profile.schema`; then the Layer-2 citation gate drops any
        field whose citation does not resolve to a real Stage 1 document/region
        (never invented). High-stakes fields keep their tighter thresholds.
        """
        profile = get_profile(state.get("line_of_business"))
        if profile is None:
            return {
                "extracted_claim": None,
                "notes": [f"stage3 extract: line '{state.get('line_of_business', LINE_UNDETERMINED)}' undetermined, skipped"],
            }
        documents = state.get("documents", [])
        prompt = build_extraction_prompt(documents, profile.schema)
        claim = self.deps.llm.complete(prompt, profile.schema)
        claim, dropped = resolve_citations(claim, documents)  # Layer-2 gate

        filled = [n for n, f in claim._cited_fields().items() if not f.is_missing]
        missing = claim.missing_required()
        return {
            "extracted_claim": claim,
            "notes": [
                f"stage3 extract: {profile.id}, {len(filled)} field(s) cited, "
                f"{len(dropped)} dropped, {len(missing)} required missing"
            ],
        }

    # --- Stage 4: Validate (deterministic rules, NO LLM) ----------------
    def validate(self, state: ClaimState) -> dict:
        """Deterministic policy / date / duplicate checks.

        PLAN.md Stage 4 — policy exists & in-force on the event date; date
        sanity; insured-item match; duplicate detection (key from the
        LineProfile). Rules only. Never approves/rejects — grades findings.
        """
        profile = get_profile(state.get("line_of_business"))
        claim = state.get("extracted_claim")
        if profile is None or claim is None:
            return {"validation": None, "notes": ["stage4 validate: skipped (no line/claim)"]}

        ref = state.get("envelope_ref")
        as_of = ref.archived_at.date() if ref is not None else date.today()
        result = validate_claim(
            claim, profile, get_policy_master(), get_validation_rules(),
            as_of=as_of, claims_registry=self.deps.claims_registry,
        )
        n_block = len(result.blocks())
        n_flag = len(result.flags())
        return {
            "validation": result,
            "notes": [f"stage4 validate: {profile.id}, {n_block} block, {n_flag} flag"],
        }

    # --- Stage 5: Completeness (deterministic rules) --------------------
    def completeness(self, state: ClaimState) -> dict:
        """Diff received documents against the detected line's checklist.

        PLAN.md Stage 5 — required set (required + conditional-when-true) minus the
        received documents (typed via the LLM port) = missing. Output feeds the
        acknowledgement (Stage 6) and the officer view.
        """
        profile = get_profile(state.get("line_of_business"))
        if profile is None:
            return {"completeness": None, "notes": ["stage5 completeness: skipped (no line)"]}
        result = assess_completeness(
            state.get("documents", []), profile.checklist,
            state.get("extracted_claim"), self.deps.llm,
        )
        return {
            "completeness": result,
            "notes": [
                f"stage5 completeness: {profile.id}, {len(result.received)} received, "
                f"{len(result.missing_required)} missing"
            ],
        }

    # --- Stage 6: Route + Acknowledge (rules + template) ----------------
    def route_acknowledge(self, state: ClaimState) -> dict:
        """Assign department + severity; prepare the deferred acknowledgement.

        PLAN.md Stage 6 — deterministic. Routing rules (from the detected line's
        profile) pick a department + triage severity, first-match-wins. The ack is
        deferred (drafted, not sent on receipt) and minimal: reference number +
        missing-document list, never coverage (PLAN.md §1).
        """
        profile = get_profile(state.get("line_of_business"))
        ref = state.get("envelope_ref")
        content_hash = ref.content_hash if ref is not None else "unknown0"
        completeness = state.get("completeness")

        if profile is None:
            # Undetermined line — no line rules to apply; send to officer triage.
            ack = build_acknowledgement(
                f"CF-{LINE_UNDETERMINED}-{content_hash[:8]}", LINE_UNDETERMINED, completeness
            )
            decision = RoutingDecision(
                department_id="unclassified_triage",
                department_name="Unclassified — officer triage",
                severity="medium", matched_rule=-1, reasons=["line undetermined"],
            )
            return {
                "routing": decision, "acknowledgement": ack,
                "notes": [f"stage6 route+ack: undetermined -> {decision.department_id}; ref {ack.reference_number}"],
            }

        decision = route(state.get("extracted_claim"), state.get("validation"), profile.routing_rules)
        ack = build_acknowledgement(f"CF-{profile.id}-{content_hash[:8]}", profile.id, completeness)
        return {
            "routing": decision,
            "acknowledgement": ack,
            "notes": [
                f"stage6 route+ack: {profile.id} -> {decision.department_id} ({decision.severity}); "
                f"ref {ack.reference_number}, {len(ack.missing_documents)} doc(s) pending"
            ],
        }

    # --- Stage 7 (terminal): staging record for the officer -------------
    def build_staging_record(self, state: ClaimState) -> dict:
        """Assemble the staging record + officer task — the pipeline's output.

        PLAN.md Stage 7 — staging-only. There is NO write path to the core
        system here; a human promotes this record. Includes citations as
        addressable references and a correction-reason field.
        """
        # register the claim key so a later duplicate can be detected (Stage 4)
        self._register_claim(state)
        # TODO: build claimflow.models.staging.StagingRecord + officer task
        return {
            "staging_record": None,
            "officer_task": None,
            "notes": ["stage7 staging: record built (stub)"],
        }

    def _register_claim(self, state: ClaimState) -> None:
        profile = get_profile(state.get("line_of_business"))
        claim = state.get("extracted_claim")
        registry = self.deps.claims_registry
        if profile is None or claim is None or registry is None:
            return
        values = [getattr(getattr(claim, f, None), "value", None) for f in profile.duplicate_key]
        if all(v is not None for v in values):
            registry.register(profile.id, tuple(str(v) for v in values))

    # --- Non-claim branch (the ~40% that isn't a new claim) -------------
    def handle_non_claim(self, state: ClaimState) -> dict:
        """Route follow-ups / documents / queries / spam to the right queue.

        PLAN.md §10 — attaching a follow-up to the right existing claim is
        harder than new-claim extraction; handled here, out of the claim path.
        """
        # TODO: route by intent to the appropriate queue (no claim record)
        return {"notes": [f"non-claim ({state.get('intent')}): queued (stub)"]}

    # --- routers (plain functions, not nodes) ---------------------------
    @staticmethod
    def route_after_ingest(state: ClaimState) -> str:
        """Short-circuit duplicates; otherwise continue to decompose."""
        return "end" if state.get("is_duplicate") else "decompose"

    @staticmethod
    def route_after_classify(state: ClaimState) -> str:
        """Only new claims pay for extraction; everything else branches off."""
        return "extract" if state.get("intent") == INTENT_NEW_CLAIM else "handle_non_claim"
